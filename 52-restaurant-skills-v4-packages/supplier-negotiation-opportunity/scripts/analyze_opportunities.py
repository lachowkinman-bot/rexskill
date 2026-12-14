#!/usr/bin/env python3
"""Identify supplier negotiation opportunities from a purchase CSV file.

The script is deterministic and uses only the Python standard library.
It groups purchases by supplier + item + specification, computes each
supplier's weighted-average unit price, compares it with the median
weighted-average price of suppliers carrying the same item/specification,
and reports the spend at stake as an *unverified upper-bound estimate*
(not realised savings).

Input CSV columns (English or Chinese headers are both accepted):
    supplier      供应商 / 供应商名称        (required)
    item          品类 / 物料 / 商品           (required)
    specification 规格                         (optional, strongly recommended)
    period        期间 / 月份 / 日期            (required)
    quantity      数量 / 采购量                (required, must be > 0)
    unit_price    单价 / 采购单价               (required, must be > 0)

Exit codes:
    0  success; output (if requested) was written and re-validated
    2  command-line / file access problem (missing argument, file not found)
    3  input data failed validation (missing column, bad value, ...)
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

FIELD_ALIASES = {
    "supplier": ["supplier", "供应商", "供应商名称"],
    "item": ["item", "category", "品类", "物料", "商品", "品名"],
    "specification": ["specification", "spec", "规格", "规格型号"],
    "period": ["period", "month", "date", "期间", "月份", "日期"],
    "quantity": ["quantity", "qty", "数量", "采购量", "到货量"],
    "unit_price": ["unit_price", "price", "单价", "采购单价", "到货单价"],
}
REQUIRED_FIELDS = ["supplier", "item", "period", "quantity", "unit_price"]


class DataError(Exception):
    """Input data failed validation."""


def parse_number(raw, field, row_no):
    text = str(raw).strip().replace(",", "").replace("，", "")
    text = text.strip("¥￥ ")
    if not text:
        raise DataError(f"第 {row_no} 行字段 {field} 为空")
    try:
        return float(text)
    except ValueError:
        raise DataError(f"第 {row_no} 行字段 {field} 不是数字: {raw!r}") from None


def load_rows(path):
    """Load and validate purchase rows. Returns (rows, has_specification)."""
    try:
        handle = open(path, newline="", encoding="utf-8-sig")
    except FileNotFoundError:
        raise
    except OSError as exc:
        raise DataError(f"无法读取输入文件: {exc}") from exc

    with handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise DataError("输入 CSV 没有表头")
        headers = [(h or "").strip() for h in reader.fieldnames]
        column_for = {}
        for canonical, aliases in FIELD_ALIASES.items():
            for alias in aliases:
                if alias in headers:
                    column_for[canonical] = alias
                    break
        missing = [f for f in REQUIRED_FIELDS if f not in column_for]
        if missing:
            expected = "、".join(FIELD_ALIASES[f][0] for f in missing)
            raise DataError(f"缺少必需列: {', '.join(missing)}（期望表头包含: {expected}）")

        rows = []
        errors = []
        for row_no, raw in enumerate(reader, start=2):
            values = {(k or "").strip(): (v or "").strip() for k, v in raw.items() if k}
            if not any(values.values()):
                continue  # skip fully blank lines
            try:
                supplier = values.get(column_for["supplier"], "")
                item = values.get(column_for["item"], "")
                period = values.get(column_for["period"], "")
                spec = values.get(column_for.get("specification", ""), "") if "specification" in column_for else ""
                if not supplier or not item or not period:
                    raise DataError(f"第 {row_no} 行供应商/品类/期间不能为空")
                quantity = parse_number(values.get(column_for["quantity"], ""), "quantity", row_no)
                unit_price = parse_number(values.get(column_for["unit_price"], ""), "unit_price", row_no)
                if quantity <= 0:
                    raise DataError(f"第 {row_no} 行数量必须大于 0")
                if unit_price <= 0:
                    raise DataError(f"第 {row_no} 行单价必须大于 0")
            except DataError as exc:
                errors.append(str(exc))
                continue
            rows.append(
                {
                    "supplier": supplier,
                    "item": item,
                    "specification": spec,
                    "period": period,
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "spend": quantity * unit_price,
                }
            )
    if errors:
        shown = "; ".join(errors[:5])
        suffix = f"（共 {len(errors)} 行错误，仅显示前 5 行）" if len(errors) > 5 else ""
        raise DataError(shown + suffix)
    if not rows:
        raise DataError("输入 CSV 没有有效数据行")
    return rows, "specification" in column_for


def analyze(rows, has_specification):
    groups = {}
    for row in rows:
        key = (row["supplier"], row["item"], row["specification"])
        group = groups.setdefault(key, {"quantity": 0.0, "spend": 0.0})
        group["quantity"] += row["quantity"]
        group["spend"] += row["spend"]

    # Benchmark per item+specification: median of supplier weighted averages.
    by_item_spec = defaultdict(dict)
    for (supplier, item, spec), group in groups.items():
        by_item_spec[(item, spec)][supplier] = group["spend"] / group["quantity"]

    benchmarks = {}
    two_supplier_groups = 0
    for item_spec, supplier_prices in by_item_spec.items():
        if len(supplier_prices) >= 2:
            benchmarks[item_spec] = median(supplier_prices.values())
            if len(supplier_prices) == 2:
                two_supplier_groups += 1
        else:
            benchmarks[item_spec] = None

    enriched = []
    for (supplier, item, spec), group in groups.items():
        weighted_price = group["spend"] / group["quantity"]
        benchmark = benchmarks[(item, spec)]
        comparable = len(by_item_spec[(item, spec)])
        if benchmark is None:
            evidence = 0.0
            potential = 0.0
            gap_rate = 0.0
        else:
            evidence = 1.0 if spec else 0.5
            potential = max(0.0, (weighted_price - benchmark) * group["quantity"])
            gap_rate = (weighted_price - benchmark) / weighted_price if weighted_price > 0 else 0.0
        enriched.append(
            {
                "supplier": supplier,
                "item": item,
                "specification": spec,
                "quantity": round(group["quantity"], 2),
                "spend": round(group["spend"], 2),
                "weighted_avg_unit_price": round(weighted_price, 4),
                "benchmark_unit_price": round(benchmark, 4) if benchmark is not None else None,
                "comparable_suppliers": comparable,
                "gap_rate_vs_benchmark_pct": round(gap_rate * 100, 2),
                "potential_saving_estimate": round(potential, 2),
                "evidence_factor": evidence,
                "_potential_raw": potential,
                "_spend_raw": group["spend"],
            }
        )

    max_potential = max((g["_potential_raw"] for g in enriched), default=0.0)
    max_spend = max((g["_spend_raw"] for g in enriched), default=0.0)
    for group in enriched:
        potential = group.pop("_potential_raw")
        spend = group.pop("_spend_raw")
        if potential <= 0 or max_potential == 0:
            group["opportunity_score"] = 0.0
            group["priority"] = "无机会" if group["benchmark_unit_price"] is not None else "基准不足-单供应商"
        else:
            score = (
                45.0 * (potential / max_potential)
                + 35.0 * (spend / max_spend if max_spend else 0.0)
                + 20.0 * group["evidence_factor"]
            )
            group["opportunity_score"] = round(score, 1)
            if score >= 70 and group["evidence_factor"] >= 1.0:
                group["priority"] = "高"
            elif score >= 40:
                group["priority"] = "中"
            else:
                group["priority"] = "低"

    opportunities = sorted(
        enriched,
        key=lambda g: (g["potential_saving_estimate"], g["spend"]),
        reverse=True,
    )

    total_spend = sum(r["spend"] for r in rows)
    if abs(sum(g["spend"] for g in opportunities) - total_spend) > 0.01:
        raise DataError("内部对账失败: 分组支出汇总与输入总支出不一致")
    supplier_totals = defaultdict(lambda: {"spend": 0.0, "quantity": 0.0, "groups": 0})
    for row in rows:
        entry = supplier_totals[row["supplier"]]
        entry["spend"] += row["spend"]
        entry["quantity"] += row["quantity"]
    for group in enriched:
        supplier_totals[group["supplier"]]["groups"] += 1
    supplier_summary = [
        {
            "supplier": supplier,
            "spend": round(v["spend"], 2),
            "spend_share_pct": round(v["spend"] / total_spend * 100, 2) if total_spend else 0.0,
            "quantity": round(v["quantity"], 2),
            "item_groups": v["groups"],
        }
        for supplier, v in sorted(supplier_totals.items(), key=lambda kv: kv[1]["spend"], reverse=True)
    ]

    warnings = []
    if not has_specification:
        warnings.append("缺少规格列: 同品类不同规格的单价不可直接比较，基准仅作线索，必须按规格/单位/税口径核对后再谈判。")
    if two_supplier_groups:
        warnings.append(f"有 {two_supplier_groups} 个品类-规格组仅有 2 家供应商，中位数基准较弱，需用外部报价或历史单价验证。")
    single = sum(1 for v in by_item_spec.values() if len(v) == 1)
    if single:
        warnings.append(f"有 {single} 个品类-规格组只有 1 家供应商，无组内基准，不应仅凭支出规模直接议价。")

    return {
        "totals": {
            "rows": len(rows),
            "total_spend": round(total_spend, 2),
            "total_quantity": round(sum(r["quantity"] for r in rows), 2),
            "suppliers": len(supplier_totals),
            "item_spec_groups": len(groups),
            "periods": sorted({r["period"] for r in rows}),
        },
        "concentration": {
            "top1_supplier_share_pct": supplier_summary[0]["spend_share_pct"] if supplier_summary else 0.0,
            "top3_supplier_share_pct": round(sum(s["spend_share_pct"] for s in supplier_summary[:3]), 2),
        },
        "supplier_summary": supplier_summary,
        "opportunities": opportunities,
        "warnings": warnings,
        "notes": [
            "potential_saving_estimate 为未验证的上限估算，不等于可实现降本；须核对规格、单位、税率口径并取得可比报价后才能作为谈判目标。",
            "opportunity_score = 45*(potential/max_potential) + 35*(spend/max_spend) + 20*evidence_factor；potential 为 0 时记 0 分。证据因子为 1 仅当有规格且组内至少 2 家供应商。",
        ],
    }


def write_and_verify(result, output_path):
    path = Path(output_path)
    if path.parent and str(path.parent) not in ("", "."):
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if not path.exists() or path.stat().st_size == 0:
        raise DataError("输出文件写入失败或为空")
    reloaded = json.loads(path.read_text(encoding="utf-8"))
    if abs(reloaded["totals"]["total_spend"] - result["totals"]["total_spend"]) > 0.01:
        raise DataError("输出验证失败: 重新读取的 JSON 总支出与计算结果不一致")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", required=True, help="采购明细 CSV 路径（表头见脚本说明）")
    parser.add_argument("--output", required=False, default=None, help="输出 JSON 路径；省略时仅打印摘要")
    args = parser.parse_args(argv)

    try:
        rows, has_specification = load_rows(args.input)
    except FileNotFoundError:
        print(f"错误: 输入文件不存在: {args.input}", file=sys.stderr)
        return 2
    except DataError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 3

    try:
        result = {"input_file": Path(args.input).name, **analyze(rows, has_specification)}
        if args.output:
            write_and_verify(result, args.output)
    except DataError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 3
    except OSError as exc:
        print(f"错误: 无法写入输出: {exc}", file=sys.stderr)
        return 2

    totals = result["totals"]
    print(f"已分析 {totals['rows']} 行，{totals['suppliers']} 家供应商，总支出 {totals['total_spend']:.2f}")
    top = result["opportunities"][0] if result["opportunities"] else None
    if top and top["potential_saving_estimate"] > 0:
        print(
            f"最大机会: {top['supplier']} / {top['item']}，"
            f"估算上限 {top['potential_saving_estimate']:.2f}（优先级 {top['priority']}，须验证后使用）"
        )
    if args.output:
        print(f"输出已写入并验证: {Path(args.output).name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
