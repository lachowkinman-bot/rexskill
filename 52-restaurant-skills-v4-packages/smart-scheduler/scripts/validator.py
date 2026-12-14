"""小时客流数据校验器。

用法:
    python scripts/validator.py --input data.json
    python scripts/validator.py --input data.csv --required hour,orders

退出码: 0=通过, 1=数据不通过/文件错误, 2=参数错误（argparse）。
支持 .json / .csv / .xlsx 输入，仅依赖标准库与 openpyxl（读 .xlsx 时）。
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

try:
    from config import COMPLETENESS_THRESHOLD, REQUIRED_FIELDS
except ImportError:  # 作为模块导入时补上脚本目录
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from config import COMPLETENESS_THRESHOLD, REQUIRED_FIELDS


def _coerce(value: Any) -> Any:
    """把字符串数字转成 int/float，其余原样返回。"""
    if isinstance(value, str):
        text = value.strip()
        try:
            return int(text)
        except ValueError:
            try:
                return float(text)
            except ValueError:
                return text
    return value


def load_rows(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """读取 .json/.csv/.xlsx，返回 (行列表, 字段名列表)。"""
    suffix = path.suffix.lower()
    if suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows_raw = payload.get("rows", payload) if isinstance(payload, dict) else payload
        if not isinstance(rows_raw, list) or not rows_raw:
            raise ValueError("JSON 数据必须是非空的记录列表（或含 rows 列表的对象）")
        rows = [dict(r) for r in rows_raw]
        fields = list(rows[0].keys())
    elif suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise ValueError("CSV 缺少表头")
            fields = list(reader.fieldnames)
            rows = [{k: _coerce(v) for k, v in row.items()} for row in reader]
    elif suffix == ".xlsx":
        import openpyxl  # 延迟导入：仅读 .xlsx 时需要

        workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            sheet = workbook.active
            values = list(sheet.iter_rows(values_only=True))
        finally:
            workbook.close()
        if not values or not values[0]:
            raise ValueError("Excel 文件为空")
        fields = [str(h) for h in values[0]]
        rows = [
            {fields[i]: _coerce(v) for i, v in enumerate(row) if fields[i] is not None}
            for row in values[1:]
            if any(v is not None for v in row)
        ]
    else:
        raise ValueError(f"不支持的输入格式: {path.suffix}（支持 .json/.csv/.xlsx）")
    if not rows:
        raise ValueError("数据为空，无可校验的记录")
    return rows, fields


def validate_rows(
    rows: list[dict[str, Any]],
    fields: list[str],
    required: tuple[str, ...] = REQUIRED_FIELDS,
    threshold: float = COMPLETENESS_THRESHOLD,
) -> dict[str, Any]:
    """校验必需字段、完整性、小时范围与订单数值。"""
    issues: list[str] = []
    missing_fields = [f for f in required if f not in fields]
    for field in missing_fields:
        issues.append(f"缺少必需字段: {field}")

    total = len(rows)
    completeness: dict[str, float] = {}
    for field in required:
        present = sum(1 for r in rows if r.get(field) not in (None, ""))
        completeness[field] = round(present / total * 100, 2) if total else 0.0
    overall = round(sum(completeness.values()) / len(completeness), 2) if completeness else 0.0
    if missing_fields:
        overall = 0.0
    elif overall < threshold:
        issues.append(f"完整性 {overall}% 低于合格线 {threshold}%")

    bad_hours = 0
    bad_orders = 0
    for row in rows:
        hour = row.get("hour")
        if hour is not None and hour != "":
            if not isinstance(hour, (int, float)) or not (0 <= hour <= 23):
                bad_hours += 1
        orders = row.get("orders")
        if orders is not None and orders != "":
            if not isinstance(orders, (int, float)) or orders < 0:
                bad_orders += 1
    if bad_hours:
        issues.append(f"hour 超出 0-23 或不是数值: {bad_hours} 行")
    if bad_orders:
        issues.append(f"orders 不是非负数值: {bad_orders} 行")

    seen: set[tuple[Any, Any]] = set()
    duplicates = 0
    if "date" in fields:
        for row in rows:
            key = (row.get("date"), row.get("hour"))
            if key in seen:
                duplicates += 1
            seen.add(key)
        if duplicates:
            issues.append(f"发现 {duplicates} 行日期+小时重复记录")

    return {
        "passed": not issues,
        "completeness": overall,
        "field_completeness": completeness,
        "missing_fields": missing_fields,
        "row_count": total,
        "issues": issues,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验小时客流数据完整性与字段。")
    parser.add_argument("--input", required=True, help="输入文件路径（.json/.csv/.xlsx），相对路径用正斜杠")
    parser.add_argument(
        "--required",
        default=",".join(REQUIRED_FIELDS),
        help="必需字段，逗号分隔（默认 hour,orders）",
    )
    parser.add_argument("--threshold", type=float, default=COMPLETENESS_THRESHOLD, help="完整性合格线百分比（默认 95）")
    args = parser.parse_args(argv)

    required = tuple(f.strip() for f in args.required.split(",") if f.strip())
    if not required:
        parser.error("--required 不能为空")

    input_path = Path(args.input)
    if not input_path.is_file():
        print(f"错误: 输入文件不存在: {args.input}", file=sys.stderr)
        return 1
    try:
        rows, fields = load_rows(input_path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"错误: 读取输入失败: {exc}", file=sys.stderr)
        return 1

    result = validate_rows(rows, fields, required, args.threshold)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
