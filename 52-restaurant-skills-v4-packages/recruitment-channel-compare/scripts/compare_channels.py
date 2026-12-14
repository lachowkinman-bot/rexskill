#!/usr/bin/env python3
"""招聘渠道效率对比的确定性计算。

读取按渠道汇总的招聘漏斗数据（每行一个渠道在一个周期内的计数），
先汇总同一渠道各行，再逐级计算转化率、入职转化、单人入职成本等指标。
所有路径都由命令行参数给出，不内置任何本机路径。

列别名（中英文均可，大小写不敏感）：
  必需: channel/渠道/招聘渠道, applicants/投递量/投递人数/简历量/申请量,
        interviews/面试量/面试人数/到面量,
        offers/offer量/发offer量/录用通知量,
        hires/入职量/入职人数/已入职人数
  可选: period/周期/月份, store/门店,
        spend/招聘费用/渠道费用/花费,
        retained_90d/90天留存人数/留存人数,
        avg_days_to_hire/平均到岗天数/招聘周期天数

口径约定：applicants>=interviews>=offers>=hires 应在渠道汇总后成立；
hires 指已入职人数（不是发出 offer 的人数），口径须在报告中写明。

退出码：0 成功；2 输入/校验错误（缺参数、缺列、负数、漏斗汇总不守恒等）；
3 输出写入或回读验证失败。错误只写到 stderr，不输出 traceback。
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path


class InputError(ValueError):
    """输入数据不合规（退出码 2）。"""


class OutputError(RuntimeError):
    """输出写入或验证失败（退出码 3）。"""


ALIASES = {
    "channel": {"channel", "渠道", "招聘渠道"},
    "period": {"period", "周期", "月份"},
    "store": {"store", "门店"},
    "applicants": {"applicants", "applications", "投递量", "投递人数", "简历量", "申请量"},
    "interviews": {"interviews", "面试量", "面试人数", "到面量"},
    "offers": {"offers", "offer量", "发offer量", "录用通知量"},
    "hires": {"hires", "入职量", "入职人数", "已入职人数"},
    "spend": {"spend", "招聘费用", "渠道费用", "花费"},
    "retained_90d": {"retained_90d", "90天留存人数", "留存人数"},
    "avg_days_to_hire": {"avg_days_to_hire", "平均到岗天数", "招聘周期天数"},
}
HEADER_TO_CANONICAL = {
    alias.lower(): canonical
    for canonical, aliases in ALIASES.items()
    for alias in aliases
}
REQUIRED = ["channel", "applicants", "interviews", "offers", "hires"]
COUNT_FIELDS = ["applicants", "interviews", "offers", "hires"]
LOW_SAMPLE_THRESHOLD = 30


def _parse_number(value, field, where):
    """把单元格解析为数字；空值返回 None，非法值报错并定位。"""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", "").rstrip("%")
    if text == "":
        return None
    try:
        return float(text)
    except ValueError as exc:
        raise InputError(f"{where}字段 '{field}' 不是数值: {value!r}") from exc


def _check_count(value, field, where):
    if value is None:
        raise InputError(f"{where}字段 '{field}' 为空")
    if value < 0:
        raise InputError(f"{where}字段 '{field}' 为负数: {value:g}")
    if not float(value).is_integer():
        raise InputError(f"{where}字段 '{field}' 应为整数计数: {value:g}")
    return int(value)


def _read_rows(path: Path):
    """读取 CSV/TSV/JSON/XLSX，返回 (原始字典行列表, 来源说明)。"""
    suffix = path.suffix.lower()
    if suffix in {".csv", ".tsv"}:
        delimiter = "\t" if suffix == ".tsv" else ","
        try:
            with path.open(newline="", encoding="utf-8-sig") as handle:
                reader = csv.DictReader(handle, delimiter=delimiter)
                if not reader.fieldnames:
                    raise InputError("输入文件没有表头")
                rows = [row for row in reader if any(
                    (v or "").strip() if isinstance(v, str) else v is not None
                    for v in row.values()
                )]
        except OSError as exc:
            raise InputError(f"无法读取输入文件 {path}: {exc}") from exc
        return rows, suffix.lstrip(".")
    if suffix == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            raise InputError(f"无法读取 JSON 输入 {path}: {exc}") from exc
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            raise InputError("JSON 输入必须是对象数组（每行一个对象）")
        return data, "json"
    if suffix == ".xlsx":
        try:
            import openpyxl  # noqa: PLC0415 仅在实际读 xlsx 时需要
        except ImportError as exc:
            raise InputError(
                "环境缺少 openpyxl，无法读取 .xlsx；请另存为 CSV 后再运行（不要猜单元格内容）"
            ) from exc
        try:
            workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
        except Exception as exc:  # noqa: BLE001 文件损坏等统一转输入错误
            raise InputError(f"无法打开 Excel 输入 {path}: {exc}") from exc
        try:
            sheet = workbook.active
            values = list(sheet.iter_rows(values_only=True))
        finally:
            workbook.close()
        if not values:
            raise InputError("Excel 输入没有数据")
        headers = ["" if h is None else str(h) for h in values[0]]
        rows = [
            dict(zip(headers, row))
            for row in values[1:]
            if any(v is not None and str(v).strip() != "" for v in row)
        ]
        return rows, "xlsx"
    raise InputError(f"不支持的输入后缀 {suffix!r}，请提供 .csv/.tsv/.json/.xlsx 文件")


def _normalise_row(raw, row_number, warnings):
    """把一行原始数据映射为标准字段并做行级校验。"""
    where = f"数据第{row_number}行"
    mapped = {}
    for header, value in raw.items():
        canonical = HEADER_TO_CANONICAL.get(str(header).strip().lower())
        if canonical is None:
            continue
        if canonical in mapped:
            raise InputError(f"{where}有多个列映射到同一字段 '{canonical}'（列 '{header}'）")
        mapped[canonical] = value

    row = {}
    channel = mapped.get("channel")
    if channel is None or str(channel).strip() == "":
        raise InputError(f"{where}缺少渠道名称（channel）")
    row["channel"] = str(channel).strip()
    for label in ("period", "store"):
        value = mapped.get(label)
        row[label] = "" if value is None else str(value).strip()
    for field in COUNT_FIELDS:
        row[field] = _check_count(
            _parse_number(mapped.get(field), field, where), field, where
        )
    # 可选字段：缺失记 None，出现但非法/为负同样拦截。
    spend = _parse_number(mapped.get("spend"), "spend", where)
    if spend is not None and spend < 0:
        raise InputError(f"{where}字段 'spend' 为负数: {spend:g}")
    row["spend"] = spend
    retained = _parse_number(mapped.get("retained_90d"), "retained_90d", where)
    if retained is not None:
        retained = _check_count(retained, "retained_90d", where)
    row["retained_90d"] = retained
    days = _parse_number(mapped.get("avg_days_to_hire"), "avg_days_to_hire", where)
    if days is not None and days < 0:
        raise InputError(f"{where}字段 'avg_days_to_hire' 为负数: {days:g}")
    row["avg_days_to_hire"] = days

    funnel = [row[f] for f in COUNT_FIELDS]
    if funnel != sorted(funnel, reverse=True):
        warnings.append(
            f"{where}（渠道 {row['channel']}）漏斗不守恒: "
            f"投递{row['applicants']}>=面试{row['interviews']}>=offer{row['offers']}>=入职{row['hires']} 不成立；"
            "可能是跨周期事件口径或录入错误，请按统一口径汇总后再比较，不要自行调平数字"
        )
    return row


def _rate(numerator, denominator):
    if numerator is None or denominator is None or denominator == 0:
        return None
    return round(numerator / denominator, 6)


def _aggregate(rows, warnings):
    """同一渠道多行相加（先汇总分子分母再算率，不平均各行率）。"""
    channels = {}
    order = []
    periods, stores = set(), set()
    for row in rows:
        name = row["channel"]
        if row["period"]:
            periods.add(row["period"])
        if row["store"]:
            stores.add(row["store"])
        if name not in channels:
            channels[name] = {
                "channel": name,
                "rows": 0,
                "spend_rows": 0,
                "retained_rows": 0,
                "days_weight_sum": 0.0,
                "days_hires_weight": 0,
            }
            for field in COUNT_FIELDS:
                channels[name][field] = 0
            channels[name]["spend"] = 0.0
            channels[name]["retained_90d"] = 0
            order.append(name)
        agg = channels[name]
        agg["rows"] += 1
        for field in COUNT_FIELDS:
            agg[field] += row[field]
        if row["spend"] is not None:
            agg["spend_rows"] += 1
            agg["spend"] += row["spend"]
        if row["retained_90d"] is not None:
            agg["retained_rows"] += 1
            agg["retained_90d"] += row["retained_90d"]
        if row["avg_days_to_hire"] is not None and row["hires"] > 0:
            agg["days_weight_sum"] += row["avg_days_to_hire"] * row["hires"]
            agg["days_hires_weight"] += row["hires"]

    results = []
    for name in order:
        agg = channels[name]
        funnel = [agg[f] for f in COUNT_FIELDS]
        if funnel != sorted(funnel, reverse=True):
            raise InputError(
                f"渠道 '{name}' 汇总后漏斗不守恒: 投递{agg['applicants']}、面试{agg['interviews']}、"
                f"offer{agg['offers']}、入职{agg['hires']}，请修正源数据或改用完整周期汇总后再运行"
            )
        spend = None
        if agg["spend_rows"] == agg["rows"]:
            spend = round(agg["spend"], 2)
        elif agg["spend_rows"] > 0:
            warnings.append(f"渠道 '{name}' 部分行缺招聘费用，费用口径不完整，不计算单人入职成本")
        retained = None
        if agg["retained_rows"] == agg["rows"]:
            retained = agg["retained_90d"]
            if retained > agg["hires"]:
                raise InputError(
                    f"渠道 '{name}' 90天留存人数 {retained} 大于入职人数 {agg['hires']}，口径不一致，请修正"
                )
        elif agg["retained_rows"] > 0:
            warnings.append(f"渠道 '{name}' 部分行缺90天留存人数，不计算留存率")

        entry = {
            "channel": name,
            "applicants": agg["applicants"],
            "interviews": agg["interviews"],
            "offers": agg["offers"],
            "hires": agg["hires"],
            "spend": spend,
            "interview_rate": _rate(agg["interviews"], agg["applicants"]),
            "offer_rate": _rate(agg["offers"], agg["interviews"]),
            "hire_rate_from_offer": _rate(agg["hires"], agg["offers"]),
            "overall_yield": _rate(agg["hires"], agg["applicants"]),
            "cost_per_hire": (
                round(spend / agg["hires"], 2)
                if spend is not None and agg["hires"] > 0 else None
            ),
            "retained_90d": retained,
            "retention_90d_rate": _rate(retained, agg["hires"]),
            "cost_per_retained_hire": (
                round(spend / retained, 2)
                if spend is not None and retained else None
            ),
            "avg_days_to_hire": (
                round(agg["days_weight_sum"] / agg["days_hires_weight"], 2)
                if agg["days_hires_weight"] > 0 else None
            ),
        }
        if agg["applicants"] < LOW_SAMPLE_THRESHOLD:
            warnings.append(
                f"渠道 '{name}' 投递量 {agg['applicants']} 小于 {LOW_SAMPLE_THRESHOLD}，"
                "转化率波动大，只能作低置信提示，不要直接宣布该渠道最优/最差"
            )
        if agg["hires"] == 0:
            warnings.append(f"渠道 '{name}' 入职人数为 0，单人入职成本不可计算（分母为 0）")
        results.append(entry)

    # 主排序：整体入职转化率优先，其次入职量；单看任一指标都可能误判，报告须结合其余列解读。
    results.sort(key=lambda e: (
        e["overall_yield"] is None,
        -(e["overall_yield"] or 0),
        -e["hires"],
        e["channel"],
    ))
    return results, sorted(periods), sorted(stores)


def _totals(results):
    totals = {field: sum(e[field] for e in results) for field in COUNT_FIELDS}
    spend = (
        round(sum(e["spend"] for e in results), 2)
        if all(e["spend"] is not None for e in results) else None
    )
    retained = (
        sum(e["retained_90d"] for e in results)
        if all(e["retained_90d"] is not None for e in results) else None
    )
    totals.update({
        "spend": spend,
        "interview_rate": _rate(totals["interviews"], totals["applicants"]),
        "offer_rate": _rate(totals["offers"], totals["interviews"]),
        "hire_rate_from_offer": _rate(totals["hires"], totals["offers"]),
        "overall_yield": _rate(totals["hires"], totals["applicants"]),
        "cost_per_hire": (
            round(spend / totals["hires"], 2)
            if spend is not None and totals["hires"] > 0 else None
        ),
        "retained_90d": retained,
        "retention_90d_rate": _rate(retained, totals["hires"]),
    })
    return totals


def _verify_output(path: Path, payload):
    """回读已写出的 JSON 并核对汇总自洽；失败抛 OutputError。"""
    try:
        reread = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise OutputError(f"输出回读失败 {path}: {exc}") from exc
    if reread.get("totals", {}).get("applicants") != payload["totals"]["applicants"]:
        raise OutputError("输出验证失败：回读的总投递量与计算结果不一致")
    if len(reread.get("channels", [])) != len(payload["channels"]):
        raise OutputError("输出验证失败：回读的渠道数与计算结果不一致")
    summed = sum(e["applicants"] for e in reread.get("channels", []))
    if summed != reread["totals"]["applicants"]:
        raise OutputError("输出验证失败：各渠道投递量之和不等于总投递量")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="招聘渠道效率对比计算（漏斗转化与单人入职成本）")
    parser.add_argument("--input", required=True, help="输入文件路径（CSV/TSV/JSON/XLSX）")
    parser.add_argument("--output", required=True, help="输出 JSON 路径")
    parser.add_argument("--detail-output", default=None, help="可选：每渠道一行明细 CSV 输出路径")
    args = parser.parse_args(argv)

    in_path, out_path = Path(args.input), Path(args.output)
    if not in_path.is_file():
        print(f"错误: 输入文件不存在: {in_path}", file=sys.stderr)
        return 2
    try:
        raw_rows, source = _read_rows(in_path)
        if not raw_rows:
            raise InputError("输入文件没有数据行")
        headers = {str(h).strip().lower() for h in raw_rows[0]} if raw_rows else set()
        mapped = {HEADER_TO_CANONICAL[h] for h in headers if h in HEADER_TO_CANONICAL}
        missing = [f for f in REQUIRED if f not in mapped]
        if missing:
            raise InputError(
                "缺少必需列: " + "、".join(missing)
                + "；必需列为 channel/applicants/interviews/offers/hires（或对应中文列名），请补齐或请用户按模板导出，不要补造数据"
            )
        warnings: list[str] = []
        rows = [_normalise_row(r, i, warnings) for i, r in enumerate(raw_rows, start=1)]
        results, periods, stores = _aggregate(rows, warnings)
    except InputError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2

    payload = {
        "source_format": source,
        "input_rows": len(rows),
        "periods": periods,
        "stores": stores,
        "channels_sorted_by": "overall_yield desc, then hires desc",
        "channels": results,
        "totals": _totals(results),
        "warnings": warnings,
    }
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        _verify_output(out_path, payload)
        if args.detail_output:
            detail_path = Path(args.detail_output)
            detail_path.parent.mkdir(parents=True, exist_ok=True)
            fields = list(results[0].keys()) if results else []
            with detail_path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                writer.writerows(results)
            with detail_path.open(newline="", encoding="utf-8") as handle:
                written = list(csv.reader(handle))
            if len(written) - 1 != len(results):
                raise OutputError("明细 CSV 回读行数与渠道数不一致")
    except (OSError, OutputError) as exc:
        print(f"错误: 输出失败: {exc}", file=sys.stderr)
        return 3

    totals = payload["totals"]
    print(
        f"完成: {len(results)} 个渠道，{payload['input_rows']} 行输入；"
        f"总投递 {totals['applicants']}、总入职 {totals['hires']}、"
        f"整体入职转化率 {totals['overall_yield']}"
    )
    for warning in warnings:
        print(f"警告: {warning}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
