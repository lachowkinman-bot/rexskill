#!/usr/bin/env python3
"""餐饮促销 ROI 确定性计算器（纯标准库）。

输入：每场活动一行的 CSV，必填列 campaign_id、baseline_revenue、
promo_revenue、promo_cost；选填 baseline_orders、promo_orders、
baseline_margin_rate、promo_margin_rate（小数，0-1）。

口径：
- promo_revenue 为折扣后实收；promo_cost 只计未在收入中体现的
  活动新增直接成本，折扣让利不得重复计入。
- 收入 ROI = 增量收入 / promo_cost（不扣经营成本，仅参考）。
- 利润 ROI = 增量利润 / promo_cost，其中增量利润已扣促销成本。
- 汇总为加权口径：合计增量 / 合计成本，不做简单平均。

退出码：0 成功；2 输入/校验/输出错误（argparse 缺参亦为 2）。
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

REQUIRED_COLUMNS = ("campaign_id", "baseline_revenue", "promo_revenue", "promo_cost")
ORDER_COLUMNS = ("baseline_orders", "promo_orders")
MARGIN_COLUMNS = ("baseline_margin_rate", "promo_margin_rate")
OPTIONAL_COLUMNS = ORDER_COLUMNS + MARGIN_COLUMNS


class InputError(ValueError):
    """输入或校验错误，定位到具体行/列。"""


def _parse_number(raw: str, *, field: str, row_no: int) -> float:
    try:
        return float(raw)
    except (TypeError, ValueError) as exc:
        raise InputError(f"第 {row_no} 行字段 {field} 不是数值: {raw!r}") from exc


def compute_rows(rows: list[dict]) -> dict:
    campaigns = []
    seen: set[str] = set()
    totals = {
        "baseline_revenue": 0.0,
        "promo_revenue": 0.0,
        "promo_cost": 0.0,
        "incremental_revenue": 0.0,
        "incremental_gross_profit_before_cost": None,
        "incremental_profit_after_cost": None,
        "baseline_orders": None,
        "promo_orders": None,
        "incremental_orders": None,
    }
    has_margin_cost = True
    has_orders = True

    for idx, row in enumerate(rows, start=2):  # CSV 第 1 行为表头
        campaign_id = (row.get("campaign_id") or "").strip()
        if not campaign_id:
            raise InputError(f"第 {idx} 行 campaign_id 为空")
        if campaign_id in seen:
            raise InputError(f"第 {idx} 行 campaign_id 重复: {campaign_id}")
        seen.add(campaign_id)

        values = {}
        for field in ("baseline_revenue", "promo_revenue", "promo_cost"):
            raw = row.get(field)
            if raw is None or str(raw).strip() == "":
                raise InputError(f"第 {idx} 行字段 {field} 缺失（活动 {campaign_id}）")
            values[field] = _parse_number(str(raw), field=field, row_no=idx)
            if values[field] < 0:
                raise InputError(f"第 {idx} 行字段 {field} 不得为负: {values[field]}")
        if values["promo_cost"] == 0:
            raise InputError(f"第 {idx} 行 promo_cost 为 0，无法计算 ROI（活动 {campaign_id}）")

        baseline_rev = values["baseline_revenue"]
        promo_rev = values["promo_revenue"]
        cost = values["promo_cost"]
        incremental_revenue = promo_rev - baseline_rev

        result: dict = {
            "campaign_id": campaign_id,
            "baseline_revenue": round(baseline_rev, 2),
            "promo_revenue": round(promo_rev, 2),
            "promo_cost": round(cost, 2),
            "incremental_revenue": round(incremental_revenue, 2),
            "revenue_roi": round(incremental_revenue / cost, 6),
        }

        # 可选订单指标：两列须同时出现。
        raw_base_orders = (row.get("baseline_orders") or "").strip()
        raw_promo_orders = (row.get("promo_orders") or "").strip()
        if bool(raw_base_orders) != bool(raw_promo_orders):
            raise InputError(
                f"第 {idx} 行订单列须成对提供（活动 {campaign_id}）"
            )
        if raw_base_orders:
            base_orders = _parse_number(raw_base_orders, field="baseline_orders", row_no=idx)
            promo_orders = _parse_number(raw_promo_orders, field="promo_orders", row_no=idx)
            if base_orders < 0 or promo_orders < 0:
                raise InputError(f"第 {idx} 行订单数不得为负（活动 {campaign_id}）")
            result["baseline_orders"] = base_orders
            result["promo_orders"] = promo_orders
            result["incremental_orders"] = promo_orders - base_orders
            if totals["baseline_orders"] is None:
                totals["baseline_orders"] = 0.0
                totals["promo_orders"] = 0.0
                totals["incremental_orders"] = 0.0
            totals["baseline_orders"] += base_orders
            totals["promo_orders"] += promo_orders
            totals["incremental_orders"] += promo_orders - base_orders
        else:
            has_orders = False

        # 可选毛利率：两列须同时出现且为 0-1 小数。
        raw_base_margin = (row.get("baseline_margin_rate") or "").strip()
        raw_promo_margin = (row.get("promo_margin_rate") or "").strip()
        if bool(raw_base_margin) != bool(raw_promo_margin):
            raise InputError(
                f"第 {idx} 行毛利率须成对提供（活动 {campaign_id}）"
            )
        if raw_base_margin:
            base_margin = _parse_number(raw_base_margin, field="baseline_margin_rate", row_no=idx)
            promo_margin = _parse_number(raw_promo_margin, field="promo_margin_rate", row_no=idx)
            for field, rate in (("baseline_margin_rate", base_margin), ("promo_margin_rate", promo_margin)):
                if not 0 <= rate <= 1:
                    raise InputError(
                        f"第 {idx} 行字段 {field} 须为 0-1 的小数（如 0.55），实际 {rate}"
                    )
            gp_before = promo_rev * promo_margin - baseline_rev * base_margin
            gp_after = gp_before - cost
            result["baseline_margin_rate"] = base_margin
            result["promo_margin_rate"] = promo_margin
            result["incremental_gross_profit_before_cost"] = round(gp_before, 2)
            result["incremental_profit_after_cost"] = round(gp_after, 2)
            result["profit_roi"] = round(gp_after / cost, 6)
            result["breakeven_incremental_revenue"] = (
                round(cost / promo_margin, 2) if promo_margin > 0 else None
            )
            result["conclusion"] = "继续" if gp_after > 0 else "调整或停止"
            if totals["incremental_gross_profit_before_cost"] is None:
                totals["incremental_gross_profit_before_cost"] = 0.0
                totals["incremental_profit_after_cost"] = 0.0
            totals["incremental_gross_profit_before_cost"] += gp_before
            totals["incremental_profit_after_cost"] += gp_after
        else:
            has_margin_cost = False
            result["conclusion"] = "仅收入口径，无法判定盈利"

        totals["baseline_revenue"] += baseline_rev
        totals["promo_revenue"] += promo_rev
        totals["promo_cost"] += cost
        totals["incremental_revenue"] += incremental_revenue
        campaigns.append(result)

    if not campaigns:
        raise InputError("输入 CSV 没有数据行")

    totals["baseline_revenue"] = round(totals["baseline_revenue"], 2)
    totals["promo_revenue"] = round(totals["promo_revenue"], 2)
    totals["promo_cost"] = round(totals["promo_cost"], 2)
    totals["incremental_revenue"] = round(totals["incremental_revenue"], 2)
    totals["revenue_roi"] = round(totals["incremental_revenue"] / totals["promo_cost"], 6)
    if has_margin_cost:
        totals["incremental_gross_profit_before_cost"] = round(
            totals["incremental_gross_profit_before_cost"], 2
        )
        totals["incremental_profit_after_cost"] = round(
            totals["incremental_profit_after_cost"], 2
        )
        totals["profit_roi"] = round(
            totals["incremental_profit_after_cost"] / totals["promo_cost"], 6
        )
        totals["conclusion"] = (
            "继续" if totals["incremental_profit_after_cost"] > 0 else "调整或停止"
        )
    else:
        totals["incremental_gross_profit_before_cost"] = None
        totals["incremental_profit_after_cost"] = None
        totals["conclusion"] = "仅收入口径，无法判定盈利"
    if not has_orders and not any("baseline_orders" in c for c in campaigns):
        totals["baseline_orders"] = None
        totals["promo_orders"] = None
        totals["incremental_orders"] = None
    elif totals["baseline_orders"] is not None:
        for key in ("baseline_orders", "promo_orders", "incremental_orders"):
            val = totals[key]
            totals[key] = int(val) if float(val).is_integer() else val

    return {"campaigns": campaigns, "totals": totals, "campaign_count": len(campaigns)}


def verify_output(path: Path, expected: dict) -> None:
    """写出后重新读取校验，防止截断或错写。"""
    try:
        written = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InputError(f"输出校验失败，无法读取 {path}: {exc}") from exc
    if written.get("campaign_count") != expected["campaign_count"]:
        raise InputError("输出校验失败：campaign_count 与输入不一致")
    if written.get("totals", {}).get("promo_cost") != expected["totals"]["promo_cost"]:
        raise InputError("输出校验失败：合计 promo_cost 与输入不一致")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="餐饮促销 ROI 计算器")
    parser.add_argument("--input", required=True, help="输入 CSV 路径（每场活动一行）")
    parser.add_argument("--output", required=True, help="输出 JSON 路径")
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    output_path = Path(args.output)

    try:
        if not input_path.is_file():
            raise InputError(f"输入文件不存在: {input_path}")
        with input_path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise InputError("输入 CSV 为空或缺少表头")
            missing = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
            if missing:
                raise InputError(f"输入 CSV 缺少必填列: {', '.join(missing)}")
            rows = [row for row in reader if any((v or "").strip() for v in row.values() if v is not None)]
        result = compute_rows(rows)
    except InputError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"错误: 读取输入失败: {exc}", file=sys.stderr)
        return 2

    try:
        if output_path.parent and str(output_path.parent) not in ("", "."):
            output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        verify_output(output_path, result)
    except InputError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"错误: 写出输出失败: {exc}", file=sys.stderr)
        return 2

    for campaign in result["campaigns"]:
        print(
            f"{campaign['campaign_id']}: 增量收入={campaign['incremental_revenue']} "
            f"收入ROI={campaign['revenue_roi']} "
            f"利润ROI={campaign.get('profit_roi', '无毛利数据')} "
            f"结论={campaign['conclusion']}"
        )
    totals = result["totals"]
    print(
        f"合计: 增量收入={totals['incremental_revenue']} 成本={totals['promo_cost']} "
        f"收入ROI={totals['revenue_roi']} 利润ROI={totals.get('profit_roi', '无毛利数据')} "
        f"结论={totals['conclusion']}"
    )
    print(f"已写出: {output_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
