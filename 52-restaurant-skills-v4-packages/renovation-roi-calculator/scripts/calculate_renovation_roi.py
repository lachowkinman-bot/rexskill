#!/usr/bin/env python3
"""老店翻新改造 ROI 测算（确定性计算，标准库实现）。

只计算增量现金流：翻新投入 + 停业损失为初始投入；
每月增量毛利（增量营收 x 增量毛利率）减去每月增量运营费用为月净增量。
输出简单 ROI、回本期、净现值（NPV）和盈亏平衡所需的月净增量。

输入（JSON 或 CSV，二选一通过 --input 传入，不猜测缺失参数）：
  必填字段
    scenario                        场景名称（非空字符串）
    renovation_capex                翻新总投入（>= 0）
    incremental_monthly_revenue     预计每月增量营收（可为负，有限数）
    incremental_gross_margin_pct    增量营收毛利率，小数形式 0..1（如 0.35 表示 35%）
    incremental_monthly_opex        每月增量运营费用（>= 0）
    evaluation_horizon_months       测算期月数（正整数）
  可选字段（缺省为 0，计算结果中会注明所用假设）
    closure_days                    停业天数（>= 0）
    baseline_daily_gross_profit     停业前日均毛利（>= 0，停业天数大于 0 时须提供）
    one_time_disruption_loss        一次性停业/迁移损失（>= 0）
    annual_discount_rate            年折现率，小数形式（>= 0，缺省 0 表示不折现）

退出码：0 = 计算成功；2 = 输入错误（文件缺失、字段缺失、数值越界等，
错误清单打印到 stderr）；1 = 输出写入或回读校验失败。
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

REQUIRED_FIELDS = (
    "scenario",
    "renovation_capex",
    "incremental_monthly_revenue",
    "incremental_gross_margin_pct",
    "incremental_monthly_opex",
    "evaluation_horizon_months",
)
OPTIONAL_NUMERIC_FIELDS = (
    "closure_days",
    "baseline_daily_gross_profit",
    "one_time_disruption_loss",
    "annual_discount_rate",
)
NON_NEGATIVE_FIELDS = (
    "renovation_capex",
    "incremental_monthly_opex",
    "closure_days",
    "baseline_daily_gross_profit",
    "one_time_disruption_loss",
    "annual_discount_rate",
)


class InputError(ValueError):
    """输入文件或字段不合法，消息中包含全部可定位的问题。"""


def _fail(errors: list[str]) -> None:
    raise InputError("\n".join(errors))


def load_scenarios(path: Path) -> list[dict]:
    """读取 JSON 或 CSV 输入，返回原始场景字典列表（数值尚未校验）。"""
    if not path.is_file():
        raise InputError(f"输入文件不存在: {path}")
    suffix = path.suffix.lower()
    if suffix == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise InputError(f"JSON 解析失败: {exc}") from exc
        if isinstance(data, dict) and "scenarios" in data:
            rows = data["scenarios"]
        elif isinstance(data, dict):
            rows = [data]
        elif isinstance(data, list):
            rows = data
        else:
            raise InputError("JSON 输入必须是对象、对象数组，或含 scenarios 数组的对象")
        if not isinstance(rows, list) or not rows:
            raise InputError("JSON 输入中没有场景（scenarios 为空）")
        for i, row in enumerate(rows, start=1):
            if not isinstance(row, dict):
                raise InputError(f"第 {i} 个场景不是对象: {row!r}")
        return rows
    if suffix == ".csv":
        try:
            with path.open(newline="", encoding="utf-8-sig") as handle:
                reader = csv.DictReader(handle)
                if not reader.fieldnames:
                    raise InputError("CSV 输入缺少表头行")
                rows = [
                    {k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k}
                    for row in reader
                ]
        except OSError as exc:
            raise InputError(f"读取 CSV 失败: {exc}") from exc
        if not rows:
            raise InputError("CSV 输入没有数据行")
        return rows
    raise InputError(f"不支持的输入格式: {path.suffix}（仅支持 .json / .csv）")


def _to_float(value, field: str, label: str, errors: list[str]) -> float | None:
    if isinstance(value, bool):
        errors.append(f"{label}: 字段 {field} 必须是数字，不能是布尔值")
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        errors.append(f"{label}: 字段 {field} 必须是数字，当前值 {value!r}")
        return None
    if not math.isfinite(number):
        errors.append(f"{label}: 字段 {field} 必须是有限数字，当前值 {value!r}")
        return None
    return number


def validate_scenarios(rows: list[dict]) -> list[dict]:
    """校验并归一化场景数值；任一问题都会汇总后一次性报错，不静默补值。"""
    errors: list[str] = []
    scenarios: list[dict] = []
    seen_names: set[str] = set()
    for idx, row in enumerate(rows, start=1):
        raw_name = row.get("scenario")
        label = f"第 {idx} 行"
        if isinstance(raw_name, str) and raw_name.strip():
            label = f"场景「{raw_name.strip()}」"
        scenario: dict = {}
        # 必填字段
        for field in REQUIRED_FIELDS:
            if field not in row or row[field] is None or (isinstance(row[field], str) and not row[field].strip()):
                errors.append(f"{label}: 缺少必填字段 {field}（请向用户索取，不要猜测）")
        if "scenario" in row and isinstance(raw_name, str) and raw_name.strip():
            name = raw_name.strip()
            scenario["scenario"] = name
            if name in seen_names:
                errors.append(f"{label}: 场景名称重复: {name}")
            seen_names.add(name)
        elif "scenario" in row and not (isinstance(raw_name, str) and raw_name.strip()):
            errors.append(f"{label}: 字段 scenario 必须是非空字符串")
        # 数值字段
        numeric_fields = [f for f in REQUIRED_FIELDS if f != "scenario"] + list(OPTIONAL_NUMERIC_FIELDS)
        for field in numeric_fields:
            if field not in row or row[field] is None or (isinstance(row[field], str) and not row[field].strip()):
                if field in OPTIONAL_NUMERIC_FIELDS:
                    scenario[field] = 0.0
                continue
            number = _to_float(row[field], field, label, errors)
            if number is not None:
                scenario[field] = number
        # 范围校验
        margin = scenario.get("incremental_gross_margin_pct")
        if margin is not None and not 0.0 <= margin <= 1.0:
            errors.append(f"{label}: incremental_gross_margin_pct 应为 0..1 的小数（如 0.35），当前 {margin}")
        for field in NON_NEGATIVE_FIELDS:
            value = scenario.get(field)
            if value is not None and value < 0:
                errors.append(f"{label}: 字段 {field} 不能为负数，当前 {value}")
        horizon = scenario.get("evaluation_horizon_months")
        if horizon is not None:
            if horizon != int(horizon) or horizon < 1:
                errors.append(f"{label}: evaluation_horizon_months 必须是正整数月数，当前 {horizon}")
            else:
                scenario["evaluation_horizon_months"] = int(horizon)
        if scenario.get("closure_days", 0.0) > 0 and scenario.get("baseline_daily_gross_profit", 0.0) <= 0:
            errors.append(f"{label}: closure_days 大于 0 时必须提供 baseline_daily_gross_profit（停业前日均毛利），否则无法计算停业损失")
        scenarios.append(scenario)
    if errors:
        _fail(errors)
    return scenarios


def compute_scenario(s: dict) -> dict:
    """对一个已校验场景做确定性测算。"""
    monthly_gross = s["incremental_monthly_revenue"] * s["incremental_gross_margin_pct"]
    monthly_net = monthly_gross - s["incremental_monthly_opex"]
    disruption_loss = s["one_time_disruption_loss"] + s["closure_days"] * s["baseline_daily_gross_profit"]
    upfront = s["renovation_capex"] + disruption_loss
    horizon = s["evaluation_horizon_months"]
    cumulative_net = monthly_net * horizon - upfront

    warnings: list[str] = []
    if upfront <= 0:
        warnings.append("初始投入为 0，简单 ROI 与回本期无定义（结果为 null）")
    if s["incremental_gross_margin_pct"] <= 0:
        warnings.append("增量毛利率为 0，增量营收不产生毛利，盈亏平衡营收无定义")
    if monthly_net <= 0:
        warnings.append("月净增量小于等于 0：增量毛利不足以覆盖增量运营费用，翻新无法靠自身回本")

    simple_roi_pct = round(cumulative_net / upfront * 100, 2) if upfront > 0 else None
    payback_months = round(upfront / monthly_net, 2) if monthly_net > 0 and upfront > 0 else None
    if payback_months is not None and payback_months > horizon:
        warnings.append(f"回本期 {payback_months} 个月超过测算期 {horizon} 个月：测算期内不能回本")

    annual_rate = s["annual_discount_rate"]
    if annual_rate > 0:
        monthly_rate = (1.0 + annual_rate) ** (1.0 / 12.0) - 1.0
        present_value = sum(monthly_net / (1.0 + monthly_rate) ** t for t in range(1, horizon + 1))
    else:
        present_value = monthly_net * horizon
    npv = round(present_value - upfront, 2)

    break_even_monthly_net = round(upfront / horizon, 2) if horizon else None
    if s["incremental_gross_margin_pct"] > 0 and break_even_monthly_net is not None:
        required_revenue = round((break_even_monthly_net + s["incremental_monthly_opex"]) / s["incremental_gross_margin_pct"], 2)
    else:
        required_revenue = None

    if monthly_net <= 0:
        decision_hint = "不回本：月净增量小于等于 0，应先核查增量毛利与增量费用假设"
    elif upfront <= 0:
        decision_hint = "初始投入为 0，无法给出回本结论，请核对投入字段"
    elif payback_months is not None and payback_months > horizon:
        decision_hint = "测算期内不回本：回本期超过测算期（还须与门店剩余租期比较）"
    elif npv < 0:
        decision_hint = "简单回本但折现后净现值为负：结论对折现率敏感，需做敏感性分析"
    else:
        decision_hint = "测算期内回本且净现值非负：仍须用保守情景复核，并核对剩余租期"

    return {
        "scenario": s["scenario"],
        "assumptions": {
            "renovation_capex": s["renovation_capex"],
            "closure_days": s["closure_days"],
            "baseline_daily_gross_profit": s["baseline_daily_gross_profit"],
            "one_time_disruption_loss": s["one_time_disruption_loss"],
            "incremental_monthly_revenue": s["incremental_monthly_revenue"],
            "incremental_gross_margin_pct": s["incremental_gross_margin_pct"],
            "incremental_monthly_opex": s["incremental_monthly_opex"],
            "evaluation_horizon_months": horizon,
            "annual_discount_rate": annual_rate,
        },
        "monthly_incremental_gross_profit": round(monthly_gross, 2),
        "monthly_net_increment": round(monthly_net, 2),
        "disruption_loss": round(disruption_loss, 2),
        "upfront_investment": round(upfront, 2),
        "cumulative_net_benefit_over_horizon": round(cumulative_net, 2),
        "simple_roi_pct": simple_roi_pct,
        "payback_months": payback_months,
        "npv": npv,
        "break_even_monthly_net": break_even_monthly_net,
        "required_incremental_monthly_revenue_to_break_even": required_revenue,
        "decision_hint": decision_hint,
        "warnings": warnings,
    }


def calculate(rows: list[dict]) -> dict:
    scenarios = validate_scenarios(rows)
    return {"scenarios": [compute_scenario(s) for s in scenarios]}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="老店翻新改造 ROI 测算：输入增量营收、毛利率、增量费用与投入，输出回本期、简单 ROI 与 NPV。",
        epilog="退出码：0 成功；2 输入错误（缺文件/缺字段/越界，清单在 stderr）；1 输出写入或回读校验失败。",
    )
    parser.add_argument("--input", required=True, help="输入 JSON 或 CSV 路径（相对路径以当前工作目录为准）")
    parser.add_argument("--output", default=None, help="输出 JSON 路径；缺省时打印到 stdout")
    args = parser.parse_args(argv)

    try:
        result = calculate(load_scenarios(Path(args.input)))
    except InputError as exc:
        print(f"error: 输入校验失败:\n{exc}", file=sys.stderr)
        return 2

    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output is None:
        print(text)
        return 0

    output_path = Path(args.output)
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(text + "\n", encoding="utf-8")
        # 输出验证：回读并重新解析，场景数必须一致、文件非空
        reread = json.loads(output_path.read_text(encoding="utf-8"))
        if len(reread.get("scenarios", [])) != len(result["scenarios"]) or output_path.stat().st_size == 0:
            print("error: 输出回读校验失败（场景数不一致或文件为空）", file=sys.stderr)
            return 1
    except OSError as exc:
        print(f"error: 写入输出失败: {exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"error: 输出回读解析失败: {exc}", file=sys.stderr)
        return 1
    print(f"已写入 {output_path}（{len(result['scenarios'])} 个场景）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
