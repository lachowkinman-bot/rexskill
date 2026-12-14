#!/usr/bin/env python3
"""把年度目标按门店份额与月份权重分解为「门店 x 月份」目标表。

确定性逻辑（仅标准库）：门店份额 = 该行权重 / 权重总和；月份份额 =
该月权重 / 月份权重总和。分配使用最大余数法（largest remainder），
保证四舍五入后的明细合计与年度总目标在最小单位上严格相等。

退出码：0 = 成功且输出已回读对账通过；2 = 输入/参数无效；
1 = 输出写入或对账失败。缺参时通过 argparse 报错，不猜测目标口径。
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path


class InputError(ValueError):
    """输入或参数无效（退出码 2）。"""


def load_month_weights(args: argparse.Namespace) -> tuple[list[float], str]:
    """返回 12 个月份权重（已归一化前的原始值校验在调用方）与来源说明。"""
    if args.month_weights_file:
        path = Path(args.month_weights_file)
        if not path.is_file():
            raise InputError(f"月份权重文件不存在: {path}")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise InputError(f"月份权重文件无法读取: {exc}") from exc
        if isinstance(data, dict):
            weights = data.get("month_weights")
        else:
            weights = data
        if not isinstance(weights, list):
            raise InputError("月份权重文件应为数组或含 month_weights 数组的对象")
        source = f"文件 {path.name}"
    elif args.month_weights:
        try:
            weights = [float(part) for part in args.month_weights.split(",") if part.strip() != ""]
        except ValueError as exc:
            raise InputError(f"--month-weights 不是数字列表: {exc}") from exc
        source = "命令行 --month-weights"
    else:
        weights = [1.0] * 12
        source = "等权（未提供月份权重时的默认假设，须在交付说明中标注）"
    if len(weights) != 12:
        raise InputError(f"月份权重必须恰好 12 个，得到 {len(weights)} 个")
    try:
        values = [float(item) for item in weights]
    except (TypeError, ValueError) as exc:
        raise InputError(f"月份权重必须为数字: {exc}") from exc
    if any(item < 0 for item in values):
        raise InputError("月份权重不能为负数")
    if sum(values) <= 0:
        raise InputError("月份权重总和必须大于 0")
    return values, source


def month_labels(start_month: str | None) -> list[str]:
    """生成 12 个月份标签；未给起始月时用相对标签，不猜测年份。"""
    if not start_month:
        return [f"第{i}月" for i in range(1, 13)]
    parts = start_month.split("-")
    if len(parts) != 2 or len(parts[0]) != 4 or len(parts[1]) != 2:
        raise InputError(f"--start-month 必须为 YYYY-MM，得到: {start_month}")
    try:
        year, month = int(parts[0]), int(parts[1])
    except ValueError as exc:
        raise InputError(f"--start-month 必须为 YYYY-MM，得到: {start_month}") from exc
    if not 1 <= month <= 12:
        raise InputError(f"--start-month 月份必须在 01-12，得到: {start_month}")
    labels = []
    for offset in range(12):
        index = (month - 1) + offset
        labels.append(f"{year + index // 12:04d}-{index % 12 + 1:02d}")
    return labels


def load_stores(path_text: str, store_column: str, weight_column: str) -> list[tuple[str, float]]:
    """读取门店权重表，返回 (门店名, 权重) 列表；校验在内部完成。"""
    path = Path(path_text)
    if not path.is_file():
        raise InputError(f"输入文件不存在: {path}")
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            fieldnames = reader.fieldnames or []
            if store_column not in fieldnames:
                raise InputError(f"输入缺少门店列 '{store_column}'，实际列: {fieldnames}")
            resolved_weight = weight_column
            if resolved_weight not in fieldnames and resolved_weight == "weight" and "baseline_revenue" in fieldnames:
                resolved_weight = "baseline_revenue"
            if resolved_weight not in fieldnames:
                raise InputError(f"输入缺少权重列 '{weight_column}'（或 baseline_revenue），实际列: {fieldnames}")
            rows: list[tuple[str, float]] = []
            seen: set[str] = set()
            for line_no, row in enumerate(reader, start=2):
                store = (row.get(store_column) or "").strip()
                raw_weight = (row.get(resolved_weight) or "").strip()
                if not store and not raw_weight:
                    continue
                if not store:
                    raise InputError(f"第 {line_no} 行门店名为空")
                if store in seen:
                    raise InputError(f"门店重复: {store}（第 {line_no} 行）")
                seen.add(store)
                try:
                    weight = float(raw_weight)
                except ValueError as exc:
                    raise InputError(f"第 {line_no} 行权重不是数字: {raw_weight!r}") from exc
                if weight < 0:
                    raise InputError(f"第 {line_no} 行权重不能为负数: {weight}")
                rows.append((store, weight))
    except OSError as exc:
        raise InputError(f"输入文件无法读取: {exc}") from exc
    if not rows:
        raise InputError("输入文件没有有效门店行")
    if sum(weight for _, weight in rows) <= 0:
        raise InputError("门店权重总和必须大于 0")
    return rows


def allocate(total_minor: int, weights: list[float]) -> list[int]:
    """最大余数法：整数分配，保证 sum(result) == total_minor。"""
    weight_sum = sum(weights)
    raw = [total_minor * weight / weight_sum for weight in weights]
    result = [int(value) for value in raw]
    remainder = total_minor - sum(result)
    order = sorted(range(len(weights)), key=lambda i: (-(raw[i] - result[i]), i))
    for index in order[:remainder]:
        result[index] += 1
    return result


def verify_output(path: Path, expected_rows: int, annual_minor: int, decimals: int,
                  store_totals_minor: dict[str, int]) -> None:
    """回读输出 CSV 并对账；不一致抛 RuntimeError（退出码 1）。"""
    scale = 10 ** decimals
    per_store: dict[str, int] = {}
    total = 0
    row_count = 0
    with path.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            row_count += 1
            try:
                minor = int(Decimal(row["target"]) * scale)
            except (InvalidOperation, ValueError, KeyError) as exc:
                raise RuntimeError(f"输出回读失败：第 {row_count} 行 target 不可解析") from exc
            total += minor
            per_store[row["store"]] = per_store.get(row["store"], 0) + minor
    if row_count != expected_rows:
        raise RuntimeError(f"输出行数 {row_count} 与预期 {expected_rows} 不一致")
    if total != annual_minor:
        raise RuntimeError(f"输出合计 {total} 与年度目标 {annual_minor} 不一致（差 {total - annual_minor}）")
    if per_store != store_totals_minor:
        raise RuntimeError(f"分门店合计与明细不一致: {per_store} != {store_totals_minor}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="把年度目标按门店份额和月份权重分解为门店 x 月份目标表，并回读对账。"
    )
    parser.add_argument("--input", required=True, help="门店权重 CSV（列 store, weight 或 baseline_revenue）")
    parser.add_argument("--annual-target", required=True, type=float, help="年度目标总数值（口径须与权重一致）")
    parser.add_argument("--output", required=True, help="输出 CSV 路径，如 out/target_table.csv")
    parser.add_argument("--report", default="", help="可选 Markdown 分解说明输出路径")
    parser.add_argument("--month-weights", default="", help="12 个逗号分隔月份权重，如 0.07,0.06,...")
    parser.add_argument("--month-weights-file", default="", help="月份权重 JSON 文件")
    parser.add_argument("--start-month", default="", help="起始月份 YYYY-MM；省略时使用「第1月..第12月」相对标签")
    parser.add_argument("--store-column", default="store", help="门店列名（默认 store）")
    parser.add_argument("--weight-column", default="weight", help="权重列名（默认 weight，缺失时回退 baseline_revenue）")
    parser.add_argument("--decimals", type=int, default=2, help="目标金额最小单位小数位（默认 2，范围 0-4）")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if not 0 <= args.decimals <= 4:
            raise InputError("--decimals 必须在 0-4 之间")
        if args.annual_target <= 0:
            raise InputError("--annual-target 必须为正数，请向用户确认年度目标数值与口径，不要猜测")
        scale = 10 ** args.decimals
        annual_minor = round(args.annual_target * scale)
        if abs(args.annual_target * scale - annual_minor) > 1e-6:
            raise InputError(f"年度目标小数位超过 --decimals={args.decimals}，请调大 --decimals 或修正目标值")
        month_weights, month_source = load_month_weights(args)
        labels = month_labels(args.start_month or None)
        stores = load_stores(args.input, args.store_column, args.weight_column)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    store_totals = allocate(annual_minor, [weight for _, weight in stores])
    store_total_by_name = {store: total for (store, _), total in zip(stores, store_totals)}
    output_path = Path(args.output)
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(["store", "month", "target"])
            fmt = f"{{:.{args.decimals}f}}"
            for (store, _weight), store_total in zip(stores, store_totals):
                monthly = allocate(store_total, month_weights)
                for label, minor in zip(labels, monthly):
                    writer.writerow([store, label, fmt.format(minor / scale)])
        verify_output(output_path, len(stores) * 12, annual_minor, args.decimals, store_total_by_name)
    except (OSError, RuntimeError) as exc:
        print(f"error: 输出或对账失败: {exc}", file=sys.stderr)
        return 1

    if args.report:
        report_path = Path(args.report)
        try:
            report_path.parent.mkdir(parents=True, exist_ok=True)
            lines = [
                "# 年度目标分解说明",
                "",
                f"- 年度目标合计: {args.annual_target}（对账通过，明细合计与总目标一致）",
                f"- 门店数: {len(stores)}，月份数: 12，明细行数: {len(stores) * 12}",
                f"- 门店权重来源: 输入文件 {Path(args.input).name}",
                f"- 月份权重来源: {month_source}",
                f"- 起始月份标签: {labels[0]} .. {labels[-1]}",
                "",
                "说明: 本表只完成数值分解；责任角色、检查点与复盘节奏见下表，交付前由用户补齐。",
                "",
                "## 跟踪与纠偏",
                "",
                "| 门店 | 月度目标 | 责任人 | 月度检查点 | 偏差阈值 | 触发后的纠偏动作 |",
                "|---|---:|---|---|---|---|",
            ]
            lines += [
                f"| {(s[0] if isinstance(s, (tuple, list)) and s else s) or f'门店{i + 1}'} | 见明细 | [待填] | 每月 5 日核对上月达成 | ±10% | 复核客流/成本假设 → 调整下月目标或补促销 → 记录原因并复测 |"
                for i, s in enumerate(stores)
            ]
            lines += [
                "",
                "> 阈值与动作是默认占位，须按门店实际经营节奏调整；不得把占位符当交付内容。",
            ]
            report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            if report_path.stat().st_size == 0:
                print("error: 说明文件写入后为空", file=sys.stderr)
                return 1
        except OSError as exc:
            print(f"error: 说明文件写入失败: {exc}", file=sys.stderr)
            return 1

    print(json.dumps({
        "status": "ok",
        "annual_target": args.annual_target,
        "verified_total_minor": annual_minor,
        "stores": len(stores),
        "rows": len(stores) * 12,
        "output": str(output_path),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
