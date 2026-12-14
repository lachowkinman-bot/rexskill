"""智能排班执行器：小时数据 -> 逐小时人手需求 -> 班次建议 -> .xlsx/.docx。

用法:
    python scripts/executor.py --input evals/fixtures/hourly_footfall.json --output-dir out
    python scripts/executor.py --input data.csv --format docx --productivity 12 --min-staff 2

退出码: 0=成功, 1=数据/文件错误, 2=参数错误（argparse）。
模板说明: --template 可选传入已有的 .xlsx 模板；模板不存在或不是有效 .xlsx 时报错退出，
不传模板则新建工作簿。所有路径使用相对路径与正斜杠书写。
"""
from __future__ import annotations

import argparse
import math
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Any

try:
    from config import DEFAULT_MIN_STAFF, DEFAULT_PRODUCTIVITY, REQUIRED_FIELDS
    from validator import load_rows
except ImportError:  # 作为模块导入时补上脚本目录
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from config import DEFAULT_MIN_STAFF, DEFAULT_PRODUCTIVITY, REQUIRED_FIELDS
    from validator import load_rows


def check_required_fields(fields: list[str]) -> None:
    missing = [f for f in REQUIRED_FIELDS if f not in fields]
    if missing:
        raise ValueError(f"缺少必需字段 {missing}，现有字段: {fields}")


def aggregate_hourly(rows: list[dict[str, Any]]) -> dict[int, float]:
    """按 hour 对多天 orders 求平均值。"""
    grouped: dict[int, list[float]] = defaultdict(list)
    for row in rows:
        hour = row.get("hour")
        orders = row.get("orders")
        if not isinstance(hour, (int, float)) or not isinstance(orders, (int, float)):
            raise ValueError(f"存在非数值 hour/orders 记录: {row!r}")
        grouped[int(hour)].append(float(orders))
    return {hour: round(mean(values), 2) for hour, values in sorted(grouped.items())}


def required_staff(avg_orders: float, productivity: float, min_staff: int) -> int:
    """所需人数 = max(最低在岗, ceil(平均订单量 / 每人每小时承接订单数))。"""
    return max(min_staff, math.ceil(avg_orders / productivity)) if avg_orders > 0 else min_staff


def build_schedule(
    hourly_avg: dict[int, float],
    productivity: float,
    min_staff: int,
    open_hour: int,
    close_hour: int,
) -> tuple[dict[int, int], list[str]]:
    """在 [open_hour, close_hour) 内逐小时计算人手；数据缺失的小时按最低人手并标记。"""
    demand: dict[int, int] = {}
    gaps: list[str] = []
    for hour in range(open_hour, close_hour):
        if hour in hourly_avg:
            demand[hour] = required_staff(hourly_avg[hour], productivity, min_staff)
        else:
            demand[hour] = min_staff
            gaps.append(f"{hour}:00 无数据，按最低在岗 {min_staff} 人占位，需人工确认")
    return demand, gaps


def suggest_shifts(demand: dict[int, int], hourly_avg: dict[int, float]) -> list[dict[str, Any]]:
    """在午市与晚市两个高峰之间找低谷切分点，给出早/晚两班建议。"""
    hours = sorted(demand)
    if not hours:
        return []
    peak_hour = max(hours, key=lambda h: hourly_avg.get(h, 0.0))
    # 在全日范围内找平均订单最低的小时作为切分参考（避开首尾小时）
    trough_candidates = hours[1:-1] if len(hours) > 2 else hours
    split = min(trough_candidates, key=lambda h: hourly_avg.get(h, 0.0))
    if split <= hours[0]:
        split = hours[len(hours) // 2]

    def block(name: str, start: int, end: int) -> dict[str, Any]:
        covered = list(range(start, end))
        return {
            "shift": name,
            "start_hour": start,
            "end_hour": end,
            "covered_hours": len(covered),
            "suggested_staff_peak": max(demand[h] for h in covered),
            "peak_hour_in_block": max(covered, key=lambda h: hourly_avg.get(h, 0.0)),
        }

    shifts = [block("早班", hours[0], split), block("晚班", split, hours[-1] + 1)]
    shifts.append({"note": f"全日最高峰在 {peak_hour}:00，该小时需 {demand[peak_hour]} 人；长班需另行安排休息窗口补位。"})
    return shifts


def _open_workbook(template: Path | None):
    import openpyxl

    if template is None:
        workbook = openpyxl.Workbook()
        workbook.remove(workbook.active)
        return workbook
    if template.suffix.lower() != ".xlsx" or not template.is_file():
        raise ValueError(f"模板文件不存在或不是 .xlsx: {template}")
    try:
        return openpyxl.load_workbook(template)
    except Exception as exc:  # 损坏/占位模板在此明确报错
        raise ValueError(f"模板不是有效的 .xlsx 工作簿: {template}（{exc}）") from exc


def _write_sheet(workbook: Any, title: str, header: list[str], rows: list[list[Any]]) -> None:
    if title in workbook.sheetnames:
        del workbook[title]
    sheet = workbook.create_sheet(title)
    sheet.append(header)
    for row in rows:
        sheet.append(row)


def write_xlsx(
    output_path: Path,
    raw_rows: list[dict[str, Any]],
    fields: list[str],
    hourly_avg: dict[int, float],
    demand: dict[int, int],
    shifts: list[dict[str, Any]],
    gaps: list[str],
    template: Path | None = None,
) -> Path:
    workbook = _open_workbook(template)
    _write_sheet(
        workbook,
        "原始数据",
        fields,
        [[row.get(f, "") for f in fields] for row in raw_rows],
    )
    _write_sheet(
        workbook,
        "小时人手需求",
        ["小时", "平均订单量", "建议人数"],
        [[f"{h}:00", hourly_avg.get(h, ""), demand[h]] for h in sorted(demand)],
    )
    shift_rows = [
        [s.get("shift", ""), s.get("start_hour", ""), s.get("end_hour", ""), s.get("covered_hours", ""), s.get("suggested_staff_peak", ""), s.get("peak_hour_in_block", "")]
        for s in shifts
        if "shift" in s
    ]
    for s in shifts:
        if "note" in s:
            shift_rows.append([s["note"]])
    _write_sheet(workbook, "排班建议", ["班次", "起始小时", "结束小时", "覆盖小时数", "高峰建议人数", "班内高峰小时"], shift_rows)
    _write_sheet(workbook, "校验说明", ["项", "内容"], [[f"缺口{i + 1}", g] for i, g in enumerate(gaps)] or [["无", "营业时段数据完整"]])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(output_path)
    return output_path


def write_docx(
    output_path: Path,
    hourly_avg: dict[int, float],
    demand: dict[int, int],
    shifts: list[dict[str, Any]],
    gaps: list[str],
) -> Path:
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError("缺少 python-docx，请安装后重试，或改用 --format xlsx") from exc

    document = Document()
    document.add_heading("排班表", level=1)
    document.add_paragraph("本报告由智能排班脚本根据小时订单数据生成。排班前请逐项核对休息窗口与用工时长约束。")
    table = document.add_table(rows=1, cols=3)
    table.rows[0].cells[0].text = "小时"
    table.rows[0].cells[1].text = "平均订单量"
    table.rows[0].cells[2].text = "建议人数"
    for hour in sorted(demand):
        cells = table.add_row().cells
        cells[0].text = f"{hour}:00"
        cells[1].text = str(hourly_avg.get(hour, ""))
        cells[2].text = str(demand[hour])
    for shift in shifts:
        if "shift" in shift:
            document.add_paragraph(
                f"{shift['shift']}: {shift['start_hour']}:00-{shift['end_hour']}:00，"
                f"覆盖 {shift['covered_hours']} 小时，高峰建议 {shift['suggested_staff_peak']} 人"
                f"（班内高峰 {shift['peak_hour_in_block']}:00）。"
            )
        elif "note" in shift:
            document.add_paragraph(shift["note"])
    for gap in gaps:
        document.add_paragraph(f"待确认: {gap}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(output_path)
    return output_path


class SkillExecutor:
    """兼容旧接口的薄封装：load -> validate -> schedule -> output。"""

    def __init__(self, productivity: float = DEFAULT_PRODUCTIVITY, min_staff: int = DEFAULT_MIN_STAFF) -> None:
        self.productivity = productivity
        self.min_staff = min_staff

    def run(self, input_path: Path, output_dir: Path, fmt: str = "xlsx", template: Path | None = None) -> Path:
        rows, fields = load_rows(input_path)
        check_required_fields(fields)
        hourly_avg = aggregate_hourly(rows)
        hours = sorted(hourly_avg)
        demand, gaps = build_schedule(hourly_avg, self.productivity, self.min_staff, hours[0], hours[-1] + 1)
        shifts = suggest_shifts(demand, hourly_avg)
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"排班表.{fmt}"
        if fmt == "xlsx":
            return write_xlsx(output_path, rows, fields, hourly_avg, demand, shifts, gaps, template)
        return write_docx(output_path, hourly_avg, demand, shifts, gaps)


def create_executor(productivity: float = DEFAULT_PRODUCTIVITY, min_staff: int = DEFAULT_MIN_STAFF) -> SkillExecutor:
    return SkillExecutor(productivity=productivity, min_staff=min_staff)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="根据小时订单数据生成排班表（.xlsx/.docx）。")
    parser.add_argument("--input", required=True, help="输入文件路径（.json/.csv/.xlsx），相对路径用正斜杠")
    parser.add_argument("--output-dir", default="out", help="输出目录（默认 out）")
    parser.add_argument("--format", choices=["xlsx", "docx"], default="xlsx", help="输出格式（默认 xlsx）")
    parser.add_argument("--productivity", type=float, default=DEFAULT_PRODUCTIVITY, help="每人每小时承接订单数（默认 15）")
    parser.add_argument("--min-staff", type=int, default=DEFAULT_MIN_STAFF, help="最低在岗人数（默认 1）")
    parser.add_argument("--template", default=None, help="可选的 .xlsx 模板路径；损坏或不存在时报错")
    args = parser.parse_args(argv)

    if args.productivity <= 0:
        parser.error("--productivity 必须大于 0")
    if args.min_staff < 1:
        parser.error("--min-staff 必须大于等于 1")

    input_path = Path(args.input)
    if not input_path.is_file():
        print(f"错误: 输入文件不存在: {args.input}", file=sys.stderr)
        return 1
    template = Path(args.template) if args.template else None

    try:
        executor = create_executor(productivity=args.productivity, min_staff=args.min_staff)
        output_path = executor.run(input_path, Path(args.output_dir), fmt=args.format, template=template)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1

    print(f"已生成: {output_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
