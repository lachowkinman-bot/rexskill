#!/usr/bin/env python3
"""Rank restaurant stores by weekly labor productivity.

Reads a CSV/TSV file with one row per store, computes revenue per work
hour (when a work-hours column is supplied for every store) or revenue
per staff member, ranks stores against the regional median, and writes
a ranking CSV plus a Markdown weekly report. Standard library only.

Exit codes: 0 = success, 2 = input validation failed, 1 = output failed.
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
from pathlib import Path

ALIASES = {
    "store_name": {"store_name", "门店", "门店名称", "门店名", "店名"},
    "store_id": {"store_id", "门店编号", "门店id", "编号"},
    "revenue": {"revenue", "营业额", "营收", "销售额"},
    "staff_count": {"staff_count", "在岗人数", "员工人数", "员工数", "人数"},
    "work_hours": {"work_hours", "总工时", "工时", "总小时"},
    "orders": {"orders", "订单数", "订单量", "单量"},
    "prev_revenue": {"prev_revenue", "上周营业额", "上期营业额"},
}
HEADER_TO_CANONICAL = {
    alias: canonical
    for canonical, aliases in ALIASES.items()
    for alias in aliases
}
DENOMINATOR_LABEL = {
    "work_hours": ("总工时", "每工时营业额"),
    "staff_count": ("在岗人数", "每人营业额"),
}


class InputError(Exception):
    """Input file is missing data or fails validation."""


def _norm_header(header: object) -> str:
    return "".join(str(header).strip().lower().split())


def _parse_float(value, field: str, row_num: int, errors: list[str]) -> float | None:
    if value is None or str(value).strip() == "":
        errors.append(f"第 {row_num} 行 {field} 缺失")
        return None
    try:
        return float(str(value).replace(",", "").strip())
    except ValueError:
        errors.append(f"第 {row_num} 行 {field} 不是数字: {value!r}")
        return None


def _parse_optional(value, field: str, row_num: int, errors: list[str]) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    return _parse_float(value, field, row_num, errors)


def read_records(path: Path) -> tuple[list[dict], str, list[str]]:
    """Read and validate the store-week table. Returns (records, denominator, notes)."""
    delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
    try:
        handle = path.open(newline="", encoding="utf-8-sig")
    except OSError as exc:
        raise InputError(f"无法读取输入文件: {path} ({exc})") from exc

    errors: list[str] = []
    notes: list[str] = []
    records: list[dict] = []
    with handle:
        reader = csv.DictReader(handle, delimiter=delimiter)
        if not reader.fieldnames:
            raise InputError("输入文件为空或缺少表头")

        column_map: dict[str, str] = {}
        seen: dict[str, str] = {}
        unknown: list[str] = []
        for raw_header in reader.fieldnames:
            canonical = HEADER_TO_CANONICAL.get(_norm_header(raw_header))
            if canonical is None:
                unknown.append(str(raw_header).strip())
                continue
            if canonical in seen:
                errors.append(f"列 {raw_header!r} 与 {seen[canonical]!r} 重复映射到同一字段 {canonical}")
                continue
            seen[canonical] = str(raw_header)
            column_map[canonical] = raw_header
        if unknown:
            notes.append(f"未识别的列已忽略: {', '.join(unknown)}")
        if errors:
            raise InputError("\n".join(errors))

        for required in ("store_name", "revenue"):
            if required not in column_map:
                raise InputError(
                    f"缺少必需字段 {required}（可用表头示例: "
                    f"{sorted(ALIASES[required])}），请补齐后重新运行，不要猜测替代列"
                )
        if "work_hours" in column_map:
            denominator = "work_hours"
        elif "staff_count" in column_map:
            denominator = "staff_count"
        else:
            raise InputError(
                "缺少人力分母列：需要 staff_count（在岗人数）或 work_hours（总工时）之一，"
                "且全区门店必须使用同一口径，请补齐后重新运行"
            )

        seen_keys: set[str] = set()
        blank_counts = {"orders": 0, "prev_revenue": 0}
        zero_prev = 0
        for offset, raw_row in enumerate(reader):
            row_num = offset + 2  # header is row 1
            if raw_row is None or all(
                value is None or str(value).strip() == "" for value in raw_row.values()
            ):
                continue

            def cell(field: str):
                header = column_map.get(field)
                return raw_row.get(header) if header is not None else None

            store_name = str(cell("store_name") or "").strip()
            if not store_name:
                errors.append(f"第 {row_num} 行门店名称缺失")
                continue
            store_id = str(cell("store_id") or "").strip()
            key = (store_id or store_name).lower()
            if key in seen_keys:
                errors.append(f"第 {row_num} 行门店重复: {store_id or store_name}")
                continue
            seen_keys.add(key)

            revenue = _parse_float(cell("revenue"), "revenue", row_num, errors)
            if revenue is not None and revenue < 0:
                errors.append(f"第 {row_num} 行 revenue 不能为负数: {revenue}")
                revenue = None
            denom_value = _parse_float(cell(denominator), denominator, row_num, errors)
            if denom_value is not None and denom_value <= 0:
                errors.append(f"第 {row_num} 行 {denominator} 必须大于 0: {denom_value}")
                denom_value = None

            orders = _parse_optional(cell("orders"), "orders", row_num, errors)
            if orders is not None and orders < 0:
                errors.append(f"第 {row_num} 行 orders 不能为负数: {orders}")
                orders = None
            prev_revenue = _parse_optional(cell("prev_revenue"), "prev_revenue", row_num, errors)
            if prev_revenue is not None and prev_revenue < 0:
                errors.append(f"第 {row_num} 行 prev_revenue 不能为负数: {prev_revenue}")
                prev_revenue = None

            if "orders" in column_map and orders is None:
                blank_counts["orders"] += 1
            if "prev_revenue" in column_map:
                if prev_revenue is None:
                    blank_counts["prev_revenue"] += 1
                elif prev_revenue == 0:
                    zero_prev += 1

            if revenue is None or denom_value is None:
                continue
            records.append(
                {
                    "store_id": store_id,
                    "store_name": store_name,
                    "revenue": revenue,
                    "denominator": denom_value,
                    "orders": orders,
                    "prev_revenue": prev_revenue,
                }
            )

    if errors:
        raise InputError("输入校验失败:\n" + "\n".join(errors))
    if len(records) < 2:
        raise InputError(f"至少需要 2 家门店才能排名，实际读到 {len(records)} 家")
    if blank_counts["orders"]:
        notes.append(f"orders 缺失 {blank_counts['orders']} 家，其客单价留空")
    if blank_counts["prev_revenue"]:
        notes.append(f"上周营业额缺失 {blank_counts['prev_revenue']} 家，其环比留空")
    if zero_prev:
        notes.append(f"上周营业额为 0 的门店有 {zero_prev} 家，其环比留空（避免除零）")
    return records, denominator, notes


def rank_records(records: list[dict]) -> tuple[list[dict], float]:
    for record in records:
        record["productivity"] = record["revenue"] / record["denominator"]
    median = statistics.median(r["productivity"] for r in records)
    ordered = sorted(
        records,
        key=lambda r: (-round(r["productivity"], 2), -r["revenue"], r["store_name"]),
    )
    previous_value: float | None = None
    previous_rank = 0
    for index, record in enumerate(ordered):
        value = round(record["productivity"], 2)
        if previous_value is None or value != previous_value:
            previous_rank = index + 1
            previous_value = value
        record["rank"] = previous_rank
        record["vs_median_pct"] = (
            (record["productivity"] - median) / median * 100 if median > 0 else None
        )
        prev = record["prev_revenue"]
        record["revenue_change_pct"] = (
            (record["revenue"] - prev) / prev * 100 if prev else None
        )
        orders = record["orders"]
        record["avg_order_value"] = (
            record["revenue"] / orders if orders else None
        )
    return ordered, median


def _fmt_money(value: float | None) -> str:
    return "" if value is None else f"{value:,.2f}"


def _fmt_pct(value: float | None) -> str:
    return "" if value is None else f"{value:+.1f}%"


def write_outputs(
    ordered: list[dict],
    median: float,
    denominator: str,
    notes: list[str],
    period: str,
    csv_path: Path,
    md_path: Path,
    owner: str = "[待填]",
    deadline: str = "[待填]",
) -> None:
    denom_label, productivity_label = DENOMINATOR_LABEL[denominator]
    fieldnames = [
        "rank", "store_id", "store_name", "revenue", "denominator_type",
        denominator, "productivity", "vs_region_median_pct",
        "orders", "avg_order_value", "prev_revenue", "revenue_change_pct",
    ]

    with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for r in ordered:
            writer.writerow(
                {
                    "rank": r["rank"],
                    "store_id": r["store_id"],
                    "store_name": r["store_name"],
                    "revenue": f"{r['revenue']:.2f}",
                    "denominator_type": denominator,
                    denominator: f"{r['denominator']:g}",
                    "productivity": f"{r['productivity']:.2f}",
                    "vs_region_median_pct": (
                        "" if r["vs_median_pct"] is None else f"{r['vs_median_pct']:.1f}"
                    ),
                    "orders": "" if r["orders"] is None else f"{r['orders']:g}",
                    "avg_order_value": _fmt_money(r["avg_order_value"]),
                    "prev_revenue": (
                        "" if r["prev_revenue"] is None else f"{r['prev_revenue']:.2f}"
                    ),
                    "revenue_change_pct": (
                        "" if r["revenue_change_pct"] is None else f"{r['revenue_change_pct']:.1f}"
                    ),
                }
            )

    top, bottom = ordered[0], ordered[-1]
    lines = [
        "# 区域经理周报：门店人效排名",
        "",
        f"- 周期：{period or '未标注（建议运行时用 --period 传入，如 2026年第14周）'}",
        f"- 门店数：{len(ordered)} 家",
        f"- 口径：全区统一按{denom_label}计算{productivity_label}（营业额 / {denom_label}）",
        f"- 区域中位人效：{median:,.2f}",
        f"- 人效最高：{top['store_name']}（{top['productivity']:,.2f}）",
        f"- 人效最低：{bottom['store_name']}（{bottom['productivity']:,.2f}）",
        "",
        "## 排名表",
        "",
        f"| 排名 | 门店 | 营业额 | {productivity_label} | 相对区域中位 | 营业额环比 | 客单价 |",
        "|---:|---|---:|---:|---:|---:|---:|",
    ]
    for r in ordered:
        lines.append(
            f"| {r['rank']} | {r['store_name']} | {_fmt_money(r['revenue'])} "
            f"| {r['productivity']:,.2f} | {_fmt_pct(r['vs_median_pct'])} "
            f"| {_fmt_pct(r['revenue_change_pct'])} | {_fmt_money(r['avg_order_value'])} |"
        )
    lines += ["", "## 数据说明", ""]
    if notes:
        lines.extend(f"- {note}" for note in notes)
    else:
        lines.append("- 必需字段齐全，无缺失备注。")
    lines.append(
        "- 排名仅基于本次提交的同一周期、同一分母口径；营业天数不足一周、停业装修或业态不同的门店应单独标注或分组比较，不要直接混排。"
    )
    lines.append("- 人效并列按四舍五入到分的人效判定；末位原因须结合排班、客流等事实核实，本表不作根因结论。")
    staff_median = statistics.median([r["denominator"] for r in ordered])
    aov_values = [r["avg_order_value"] for r in ordered if r.get("avg_order_value") is not None]
    aov_median = statistics.median(aov_values) if aov_values else None
    bottom_n = ordered[-3:] if len(ordered) >= 3 else ordered[-1:]
    lines += [
        "",
        "## 末位门店诊断行动闭环",
        "",
        "| 门店 | 排名 | 相对区域中位 | 营业额环比 | 待核实事实 | 建议动作 | 负责人 | 截止日 | 复测指标 |",
        "|---:|---:|---:|---:|---|---|---|---|---|",
    ]
    for r in bottom_n:
        facts = []
        change = r.get("revenue_change_pct")
        if change is not None and change < -5:
            facts.append(f"营业额环比 {change:+.1f}%")
        if len(ordered) >= 4 and r["denominator"] > staff_median:
            facts.append("人数/工时高于区域中位")
        if aov_median is not None and r.get("avg_order_value") is not None and r["avg_order_value"] < aov_median:
            facts.append("客单价低于区域中位")
        if r.get("vs_median_pct") is not None and r["vs_median_pct"] < -10:
            facts.append(f"人效低于区域中位 {abs(r['vs_median_pct']):.1f}%")
        fact_text = "；".join(facts) if facts else "指标接近区域中位，需核实营业天数/停业装修"
        lines.append(
            f"| {r['store_name']} | {r['rank']} | {_fmt_pct(r['vs_median_pct'])} | {_fmt_pct(change)} "
            f"| {fact_text} | 按顺序核实：营业天数 → 排班工时 → 客流 → 客单价；确认原因后制定整改并下周复测 "
            f"| {owner} | {deadline} | 下周同口径{productivity_label} |"
        )
    lines += ["", "> 只列事实与待核实项；核实后再写原因与措施，不在本表中直接下根因结论。"]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Output verification: both files exist, are non-empty, and the CSV
    # row count matches the number of ranked stores.
    for output in (csv_path, md_path):
        if not output.is_file() or output.stat().st_size == 0:
            raise RuntimeError(f"输出验证失败，文件为空或不存在: {output}")
    with csv_path.open(newline="", encoding="utf-8-sig") as handle:
        written = sum(1 for _ in csv.DictReader(handle))
    if written != len(ordered):
        raise RuntimeError(f"输出验证失败，排名 CSV 行数 {written} 与门店数 {len(ordered)} 不一致")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="按人效（营业额/总工时或在岗人数）对门店排名并生成周报。"
    )
    parser.add_argument("input", help="门店周数据 CSV/TSV 路径（每行一家门店）")
    parser.add_argument("--output-csv", help="排名 CSV 输出路径（默认放在输入文件旁）")
    parser.add_argument("--output-md", help="Markdown 周报输出路径（默认放在输入文件旁）")
    parser.add_argument("--period", default="", help="周期标签，如 2026年第14周")
    parser.add_argument("--owner", default="[待填]", help="行动闭环的责任人（交付前必须填写）")
    parser.add_argument("--deadline", default="[待填]", help="行动闭环的截止日（交付前必须填写）")
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    csv_path = Path(args.output_csv) if args.output_csv else input_path.with_name(f"{input_path.stem}_ranking.csv")
    md_path = Path(args.output_md) if args.output_md else input_path.with_name(f"{input_path.stem}_rank_report.md")

    try:
        records, denominator, notes = read_records(input_path)
        ordered, median = rank_records(records)
    except InputError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    try:
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        write_outputs(ordered, median, denominator, notes, args.period, csv_path, md_path, args.owner, args.deadline)
    except (OSError, RuntimeError) as exc:
        print(f"输出失败: {exc}", file=sys.stderr)
        return 1

    print(f"已生成排名 CSV: {csv_path}")
    print(f"已生成周报 Markdown: {md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
