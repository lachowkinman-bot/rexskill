#!/usr/bin/env python3
"""Predict restaurant employee turnover risk with a transparent rule-based score.

Reads an employee-level CSV/JSON/XLSX snapshot, scores each employee from
available signals (tenure, absence, overtime, night shifts, schedule changes,
satisfaction, performance, pay competitiveness, training and promotion wait),
and writes a JSON or CSV risk list plus a per-store roll-up.

The score is a triage ranking for stay-interview follow-up only. It is not a
determination that an employee will resign, and it must not be used as the
sole basis for discipline or dismissal.

Exit codes: 0 = success, 2 = input/validation error, 1 = output/write error.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

EXIT_OK = 0
EXIT_OUTPUT_ERROR = 1
EXIT_INPUT_ERROR = 2

MANDATORY_FIELDS = [
    "employee_id",
    "store",
    "tenure_months",
    "absence_days_30d",
    "overtime_hours_30d",
    "satisfaction_1_5",
]
OPTIONAL_FIELDS = [
    "night_shifts_30d",
    "schedule_changes_30d",
    "performance_score",
    "pay_ratio_to_market",
    "training_completed",
    "promotion_wait_months",
    "left_90d",
]

# Canonical field -> accepted header aliases (matched case-insensitively).
ALIASES: dict[str, list[str]] = {
    "employee_id": ["employee_id", "employeeid", "id", "工号", "员工编号", "员工id"],
    "store": ["store", "门店", "门店名称", "店面"],
    "tenure_months": ["tenure_months", "在职月数", "工龄月数", "司龄月数", "tenure"],
    "absence_days_30d": ["absence_days_30d", "近30天缺勤天数", "缺勤天数", "absent_days"],
    "overtime_hours_30d": ["overtime_hours_30d", "近30天加班小时", "加班小时", "overtime_hours"],
    "night_shifts_30d": ["night_shifts_30d", "近30天夜班次数", "夜班次数", "night_shifts"],
    "schedule_changes_30d": [
        "schedule_changes_30d", "近30天排班变更次数", "排班变更次数", "schedule_changes",
    ],
    "performance_score": ["performance_score", "绩效评分", "绩效分数", "performance"],
    "satisfaction_1_5": ["satisfaction_1_5", "满意度", "员工满意度", "satisfaction"],
    "pay_ratio_to_market": [
        "pay_ratio_to_market", "pay_ratio", "薪资竞争力", "薪酬市场比", "薪资市场比",
    ],
    "training_completed": ["training_completed", "培训完成", "是否完成培训", "training"],
    "promotion_wait_months": [
        "promotion_wait_months", "晋升等待月数", "距上次晋升月数", "months_since_promotion",
    ],
    "left_90d": ["left_90d", "90天内是否离职", "是否离职", "left"],
}

# Inclusive validation ranges. Values outside a range abort the run instead
# of being silently rescaled by guessing the user's unit.
RANGES: dict[str, tuple[float, float]] = {
    "tenure_months": (0, 600),
    "absence_days_30d": (0, 31),
    "overtime_hours_30d": (0, 744),
    "night_shifts_30d": (0, 31),
    "schedule_changes_30d": (0, 100),
    "performance_score": (0, 100),
    "satisfaction_1_5": (1, 5),
    "pay_ratio_to_market": (0.3, 2.0),
    "promotion_wait_months": (0, 600),
}

COMPONENT_LABELS = {
    "tenure": "司龄短",
    "absence": "近30天缺勤多",
    "overtime": "加班强度高",
    "night_shifts": "夜班多",
    "schedule_changes": "排班变更频繁",
    "satisfaction": "满意度低",
    "performance": "绩效评分低",
    "pay_ratio": "薪酬低于市场同岗水平",
    "training": "关键培训未完成",
    "promotion_wait": "晋升等待时间长",
}

SUGGESTED_VERIFICATION = {
    "tenure": "入职早期重点跟进：带教安排、排班适应和阶段目标反馈",
    "absence": "确认缺勤原因（健康、家庭或排班冲突），不要直接归因为离职意向",
    "overtime": "复核当月工时、休息日和连续工作天数，检查排班强度",
    "night_shifts": "复核夜班分布与休息恢复，检查是否长期集中在少数人身上",
    "schedule_changes": "了解临时改班原因，确认提前通知和员工接受度",
    "satisfaction": "安排留任访谈，核对班次、主管沟通和发展诉求",
    "performance": "确认绩效低分原因（上手、带教或岗位匹配），先给辅导机会",
    "pay_ratio": "对照门店同岗薪酬带宽复核，不承诺未经批准的调薪",
    "training": "确认未完成培训的原因并补排培训时间",
    "promotion_wait": "确认晋升标准与时间预期，明确下一步发展路径",
}


class InputError(Exception):
    """Raised for any input/validation problem (exit code 2)."""


def _normalise_header(header: str) -> str:
    return str(header).strip().lower()


def _canonicalise(raw_rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Map alias headers to canonical fields. Returns (rows, present, missing_optional)."""
    if not raw_rows:
        raise InputError("输入没有数据行：请提供至少一条员工记录后重试。")
    alias_to_canonical: dict[str, str] = {}
    for canonical, aliases in ALIASES.items():
        for alias in aliases:
            alias_to_canonical[_normalise_header(alias)] = canonical

    first_keys = list(raw_rows[0].keys())
    mapping: dict[str, str] = {}
    collisions: list[str] = []
    for key in first_keys:
        canonical = alias_to_canonical.get(_normalise_header(str(key)))
        if canonical is None:
            continue
        if canonical in mapping.values():
            collisions.append(canonical)
        mapping[str(key)] = canonical
    if collisions:
        raise InputError(f"同一字段有多个列对应同一含义：{sorted(set(collisions))}，请只保留一列。")

    present_canonical = set(mapping.values())
    missing_mandatory = [f for f in MANDATORY_FIELDS if f not in present_canonical]
    if missing_mandatory:
        raise InputError(
            "缺少必需字段：" + "、".join(missing_mandatory)
            + "。必需字段为 employee_id、store、tenure_months、absence_days_30d、"
              "overtime_hours_30d、satisfaction_1_5（中文别名见 templates/data_template.md）。"
              "请补齐列名/数据后重试，不要猜测缺失字段。"
        )

    rows: list[dict[str, Any]] = []
    for raw in raw_rows:
        row: dict[str, Any] = {}
        for raw_key, canonical in mapping.items():
            row[canonical] = raw.get(raw_key)
        rows.append(row)
    missing_optional = [f for f in OPTIONAL_FIELDS if f not in present_canonical]
    return rows, sorted(present_canonical), missing_optional


def _read_csv(path: Path) -> list[dict[str, Any]]:
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise InputError("CSV 缺少表头行。")
            return [dict(row) for row in reader if any(
                (v or "").strip() for v in row.values() if v is not None)]
    except UnicodeDecodeError as exc:
        raise InputError(f"CSV 编码无法读取（请保存为 UTF-8）：{exc}") from exc
    except OSError as exc:
        raise InputError(f"无法读取输入文件：{exc}") from exc


def _read_json(path: Path) -> list[dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InputError(f"JSON 读取失败：{exc}") from exc
    if isinstance(data, dict):
        for key in ("employees", "data", "rows"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
        else:
            raise InputError("JSON 顶层需为记录数组，或包含 employees/data/rows 数组。")
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise InputError("JSON 需为对象数组，每条记录是一个对象。")
    return data


def _read_xlsx(path: Path) -> list[dict[str, Any]]:
    try:
        import openpyxl  # noqa: PLC0415  (optional dependency, only for .xlsx input)
    except ImportError as exc:
        raise InputError("读取 .xlsx 需要安装 openpyxl，或将文件另存为 .csv 后重试。") from exc
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001
        raise InputError(f"无法打开 Excel 文件：{exc}") from exc
    try:
        ws = wb.worksheets[0]
        rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()
    if not rows:
        raise InputError("Excel 第一个工作表为空。")
    headers = [str(h) if h is not None else "" for h in rows[0]]
    out = []
    for values in rows[1:]:
        if all(v is None or str(v).strip() == "" for v in values):
            continue
        out.append({headers[i]: values[i] for i in range(min(len(headers), len(values)))})
    return out


def read_rows(path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return _read_csv(path)
    if suffix == ".json":
        return _read_json(path)
    if suffix in (".xlsx", ".xlsm"):
        return _read_xlsx(path)
    raise InputError(f"不支持的输入格式 '{suffix or '(无扩展名)'}'：请提供 .csv、.json 或 .xlsx。")


def _parse_number(value: Any, field: str, where: str) -> float | None:
    if value is None or (isinstance(value, str) and value.strip() in ("", "-", "NA", "N/A")):
        return None
    if isinstance(value, bool):
        raise InputError(f"{where}字段 {field} 应为数字，得到布尔值 {value!r}。")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise InputError(f"{where}字段 {field} 应为数字，得到 {value!r}。") from exc
    low, high = RANGES[field]
    if not (low <= number <= high):
        raise InputError(
            f"{where}字段 {field}={number} 超出合理范围 [{low}, {high}]。"
            "请核对单位（例如 pay_ratio_to_market 应填 0.9 而不是 90，绩效应为 0-100 分）后重试。"
        )
    return number


def _parse_bool(value: Any, field: str, where: str) -> bool | None:
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    text = str(value).strip().lower()
    if text in ("1", "true", "yes", "y", "是", "已完成"):
        return True
    if text in ("0", "false", "no", "n", "否", "未完成"):
        return False
    raise InputError(f"{where}字段 {field} 应为 1/0 或 是/否，得到 {value!r}。")


def _parse_label(value: Any, where: str) -> int | None:
    parsed = _parse_bool(value, "left_90d", where)
    if parsed is None:
        return None
    return 1 if parsed else 0


# --- scoring components: each returns awarded points or None if unavailable ---
def _pts_tenure(v: float | None) -> float | None:
    if v is None: return None
    if v <= 3: return 18.0
    if v <= 6: return 14.0
    if v <= 12: return 9.0
    if v <= 24: return 4.0
    return 0.0


def _pts_absence(v: float | None) -> float | None:
    if v is None: return None
    if v >= 6: return 16.0
    if v >= 4: return 12.0
    if v >= 2: return 7.0
    if v >= 1: return 3.0
    return 0.0


def _pts_overtime(v: float | None) -> float | None:
    if v is None: return None
    if v >= 40: return 12.0
    if v >= 30: return 9.0
    if v >= 20: return 5.0
    if v >= 10: return 2.0
    return 0.0


def _pts_night_shifts(v: float | None) -> float | None:
    if v is None: return None
    if v >= 8: return 8.0
    if v >= 5: return 5.0
    if v >= 3: return 3.0
    return 0.0


def _pts_schedule_changes(v: float | None) -> float | None:
    if v is None: return None
    if v >= 4: return 6.0
    if v >= 2: return 3.0
    return 0.0


def _pts_satisfaction(v: float | None) -> float | None:
    if v is None: return None
    if v <= 1: return 12.0
    if v <= 2: return 9.0
    if v <= 3: return 5.0
    if v <= 4: return 2.0
    return 0.0


def _pts_performance(v: float | None) -> float | None:
    if v is None: return None
    if v < 60: return 8.0
    if v < 70: return 5.0
    if v < 80: return 2.0
    return 0.0


def _pts_pay_ratio(v: float | None) -> float | None:
    if v is None: return None
    if v < 0.85: return 10.0
    if v < 0.95: return 7.0
    if v < 1.0: return 4.0
    if v < 1.05: return 2.0
    return 0.0


def _pts_training(v: bool | None) -> float | None:
    if v is None: return None
    return 0.0 if v else 4.0


def _pts_promotion_wait(v: float | None) -> float | None:
    if v is None: return None
    if v >= 12: return 6.0
    if v >= 6: return 3.0
    return 0.0


COMPONENTS: list[tuple[str, float]] = [
    ("tenure", 18.0), ("absence", 16.0), ("overtime", 12.0), ("night_shifts", 8.0),
    ("schedule_changes", 6.0), ("satisfaction", 12.0), ("performance", 8.0),
    ("pay_ratio", 10.0), ("training", 4.0), ("promotion_wait", 6.0),
]

BAND_HIGH = 65.0
BAND_WATCH = 40.0
MIN_COVERAGE = 0.50  # below this available-signal coverage the band is unreliable


def score_employee(values: dict[str, Any]) -> dict[str, Any]:
    awarded = {
        "tenure": _pts_tenure(values["tenure_months"]),
        "absence": _pts_absence(values["absence_days_30d"]),
        "overtime": _pts_overtime(values["overtime_hours_30d"]),
        "night_shifts": _pts_night_shifts(values.get("night_shifts_30d")),
        "schedule_changes": _pts_schedule_changes(values.get("schedule_changes_30d")),
        "satisfaction": _pts_satisfaction(values["satisfaction_1_5"]),
        "performance": _pts_performance(values.get("performance_score")),
        "pay_ratio": _pts_pay_ratio(values.get("pay_ratio_to_market")),
        "training": _pts_training(values.get("training_completed")),
        "promotion_wait": _pts_promotion_wait(values.get("promotion_wait_months")),
    }
    max_by_name = dict(COMPONENTS)
    available = {k: v for k, v in awarded.items() if v is not None}
    available_max = sum(max_by_name[k] for k in available)
    raw_points = sum(available.values())
    coverage = round(available_max / 100.0, 3) if available_max else 0.0
    score = round(100.0 * raw_points / available_max, 1) if available_max else None

    if score is None or coverage < MIN_COVERAGE:
        band = "数据不足"
        confidence = "低"
    else:
        band = "高风险" if score >= BAND_HIGH else ("重点关注" if score >= BAND_WATCH else "低风险")
        confidence = "高" if coverage >= 0.80 else ("中" if coverage >= 0.55 else "低")

    ranked_drivers = sorted(available.items(), key=lambda kv: (-kv[1], kv[0]))
    top_drivers = [COMPONENT_LABELS[k] for k, pts in ranked_drivers if pts > 0][:3]
    verifications = [SUGGESTED_VERIFICATION[k] for k, pts in ranked_drivers if pts > 0][:3]
    return {
        "score": score,
        "band": band,
        "confidence": confidence,
        "signal_coverage": coverage,
        "raw_points": round(raw_points, 1),
        "available_max_points": available_max,
        "points_breakdown": {k: round(v, 1) for k, v in available.items()},
        "top_drivers": top_drivers,
        "suggested_verifications": verifications,
    }


def build_report(rows: list[dict[str, Any]], present: list[str], missing_optional: list[str],
                 source_name: str) -> dict[str, Any]:
    seen_ids: set[str] = set()
    employees: list[dict[str, Any]] = []
    for index, row in enumerate(rows):
        where = f"第 {index + 1} 条记录："
        employee_id = str(row.get("employee_id") or "").strip()
        if not employee_id:
            raise InputError(f"{where}employee_id 为空，请补齐员工编号（不要用姓名代替）。")
        if employee_id in seen_ids:
            raise InputError(f"{where}employee_id '{employee_id}' 重复，请检查是否重复录入同一员工。")
        seen_ids.add(employee_id)
        store = str(row.get("store") or "").strip()
        if not store:
            raise InputError(f"{where}store 为空，请补齐门店。")

        values: dict[str, Any] = {}
        for field in MANDATORY_FIELDS + OPTIONAL_FIELDS:
            if field == "left_90d":
                values[field] = _parse_label(row.get(field), where) if field in row else None
            elif field == "training_completed":
                values[field] = _parse_bool(row.get(field), field, where) if field in row else None
            elif field in RANGES:
                values[field] = _parse_number(row.get(field), field, where) if field in row else None

        # Mandatory numeric signals must be non-blank for a scorable record.
        blanks = [f for f in ("tenure_months", "absence_days_30d", "overtime_hours_30d",
                              "satisfaction_1_5") if values.get(f) is None]
        scored = score_employee(values)
        employees.append({
            "employee_id": employee_id,
            "store": store,
            "left_90d": values.get("left_90d"),
            "blank_mandatory_signals": blanks,
            **scored,
        })

    scored_employees = [e for e in employees if e["band"] != "数据不足"]
    scored_employees.sort(key=lambda e: (-(e["score"] or 0), e["employee_id"]))

    stores: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for emp in employees:
        stores[emp["store"]].append(emp)
    store_summary = []
    for store in sorted(stores):
        members = stores[store]
        scored = [m for m in members if m["band"] != "数据不足"]
        labelled = [m for m in members if m["left_90d"] is not None]
        store_summary.append({
            "store": store,
            "employee_count": len(members),
            "high_risk_count": sum(1 for m in members if m["band"] == "高风险"),
            "watch_count": sum(1 for m in members if m["band"] == "重点关注"),
            "low_risk_count": sum(1 for m in members if m["band"] == "低风险"),
            "insufficient_data_count": sum(1 for m in members if m["band"] == "数据不足"),
            "avg_score": round(sum(m["score"] for m in scored) / len(scored), 1) if scored else None,
            "actual_left_90d_count": sum(m["left_90d"] for m in labelled) if labelled else None,
            "actual_turnover_rate_90d": (
                round(sum(m["left_90d"] for m in labelled) / len(labelled), 3) if labelled else None),
            "labelled_count": len(labelled),
        })

    labelled_all = [e for e in employees if e["left_90d"] is not None and e["band"] != "数据不足"]
    calibration = None
    if labelled_all:
        by_band = {}
        for band in ("高风险", "重点关注", "低风险"):
            members = [e for e in labelled_all if e["band"] == band]
            by_band[band] = {
                "labelled_count": len(members),
                "actual_left_count": sum(e["left_90d"] for e in members),
                "actual_leave_rate": (
                    round(sum(e["left_90d"] for e in members) / len(members), 3) if members else None),
            }
        calibration = {
            "labelled_count": len(labelled_all),
            "note": "样本少于 30 条时仅作方向性参考，不要据此宣称预测准确率。",
            "by_band": by_band,
        }

    return {
        "metadata": {
            "source_file": source_name,
            "input_rows": len(employees),
            "scored_rows": len(scored_employees),
            "insufficient_data_rows": len(employees) - len(scored_employees),
            "fields_present": present,
            "optional_fields_missing": missing_optional,
            "band_thresholds": {"high_risk_min": BAND_HIGH, "watch_min": BAND_WATCH},
            "scoring_note": "分数按可用信号满分缩放（signal_coverage<0.5 记为数据不足）；"
                            "比较员工或门店时必须同时看 signal_coverage，不能只看分数。",
        },
        "use_note": "风险分仅用于优先安排留任访谈，不得作为离职认定或处罚/辞退的唯一依据；"
                    "left_90d 仅用于事后校准，不参与评分（避免未来信息泄漏）。",
        "employees": scored_employees + [e for e in employees if e["band"] == "数据不足"],
        "store_summary": store_summary,
        "calibration": calibration,
    }


def write_json(report: dict[str, Any], out_path: Path) -> None:
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def write_csv(report: dict[str, Any], out_path: Path) -> None:
    fields = ["employee_id", "store", "score", "band", "confidence", "signal_coverage",
              "raw_points", "available_max_points", "top_drivers", "suggested_verifications"]
    with out_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for emp in report["employees"]:
            writer.writerow({
                "employee_id": emp["employee_id"], "store": emp["store"],
                "score": emp["score"], "band": emp["band"], "confidence": emp["confidence"],
                "signal_coverage": emp["signal_coverage"], "raw_points": emp["raw_points"],
                "available_max_points": emp["available_max_points"],
                "top_drivers": "；".join(emp["top_drivers"]),
                "suggested_verifications": "；".join(emp["suggested_verifications"]),
            })


def write_xlsx(report: dict[str, Any], out_path: Path) -> None:
    try:
        import openpyxl  # noqa: PLC0415
        from openpyxl.styles import Font, PatternFill  # noqa: PLC0415
    except ImportError as exc:
        raise InputError("生成 .xlsx 需要安装 openpyxl，或改用 .json/.csv 输出。") from exc
    wb = openpyxl.Workbook()
    header_fill = PatternFill("solid", fgColor="4472C4")
    header_font = Font(bold=True, color="FFFFFF")

    def fill_sheet(ws, headers: list[str], data_rows: list[list[Any]]) -> None:
        ws.append(headers)
        for col in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col)
            cell.fill = header_fill
            cell.font = header_font
        for row in data_rows:
            ws.append(row)
        widths = [max(len(str(h)), 12) for h in headers]
        for idx, width in enumerate(widths, start=1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = min(width + 4, 60)

    ws = wb.active
    ws.title = "员工风险清单"
    fill_sheet(
        ws,
        ["工号", "门店", "风险分", "风险分档", "置信度", "信号覆盖率", "主要触发信号", "建议先核实"],
        [[e["employee_id"], e["store"], e["score"], e["band"], e["confidence"],
          e["signal_coverage"], "；".join(e["top_drivers"]),
          "；".join(e["suggested_verifications"])] for e in report["employees"]],
    )
    ws2 = wb.create_sheet("门店汇总")
    fill_sheet(
        ws2,
        ["门店", "员工数", "高风险人数", "重点关注人数", "低风险人数", "数据不足人数",
         "平均风险分", "90天实际离职人数", "90天实际离职率"],
        [[s["store"], s["employee_count"], s["high_risk_count"], s["watch_count"],
          s["low_risk_count"], s["insufficient_data_count"], s["avg_score"],
          s["actual_left_90d_count"], s["actual_turnover_rate_90d"]]
         for s in report["store_summary"]],
    )
    ws3 = wb.create_sheet("口径说明")
    notes = [
        ["用途边界", report["use_note"]],
        ["评分口径", report["metadata"]["scoring_note"]],
        ["分档阈值", f"高风险>={BAND_HIGH}；重点关注>={BAND_WATCH}；信号覆盖率<0.5 记为数据不足"],
        ["因素满分", "；".join(f"{COMPONENT_LABELS[k]}={int(v)}" for k, v in COMPONENTS)],
        ["校准说明", (report["calibration"] or {}).get("note", "无 left_90d 标签，未做校准。")],
    ]
    fill_sheet(ws3, ["项目", "说明"], notes)
    wb.save(out_path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Predict restaurant employee turnover risk (transparent rule-based score).")
    parser.add_argument("input", help="input .csv/.json/.xlsx employee snapshot")
    parser.add_argument("output", help="output .json or .csv risk list")
    parser.add_argument("--xlsx-output", default=None,
                        help="optional .xlsx workbook with employee list and store summary")
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    output_path = Path(args.output)
    if not input_path.is_file():
        print(f"错误：输入文件不存在：{input_path.name}。请确认路径后重试，不要猜测数据位置。",
              file=sys.stderr)
        return EXIT_INPUT_ERROR
    if output_path.suffix.lower() not in (".json", ".csv"):
        print("错误：--output 仅支持 .json 或 .csv 后缀（Excel 请用 --xlsx-output）。", file=sys.stderr)
        return EXIT_INPUT_ERROR
    if args.xlsx_output and Path(args.xlsx_output).suffix.lower() != ".xlsx":
        print("错误：--xlsx-output 必须以 .xlsx 结尾。", file=sys.stderr)
        return EXIT_INPUT_ERROR
    try:
        if output_path.resolve() == input_path.resolve():
            raise InputError("输出路径不能与输入路径相同，以免覆盖源数据。")
        raw_rows = read_rows(input_path)
        rows, present, missing_optional = _canonicalise(raw_rows)
        report = build_report(rows, present, missing_optional, input_path.name)
    except InputError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return EXIT_INPUT_ERROR

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        if output_path.suffix.lower() == ".json":
            write_json(report, output_path)
        else:
            write_csv(report, output_path)
        if args.xlsx_output:
            xlsx_path = Path(args.xlsx_output)
            xlsx_path.parent.mkdir(parents=True, exist_ok=True)
            write_xlsx(report, xlsx_path)
            if not xlsx_path.is_file() or xlsx_path.stat().st_size == 0:
                print("错误：Excel 输出未生成或为空文件。", file=sys.stderr)
                return EXIT_OUTPUT_ERROR
    except InputError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return EXIT_INPUT_ERROR
    except OSError as exc:
        print(f"错误：写入输出失败：{exc}", file=sys.stderr)
        return EXIT_OUTPUT_ERROR

    if not output_path.is_file() or output_path.stat().st_size == 0:
        print("错误：输出文件未生成或为空。", file=sys.stderr)
        return EXIT_OUTPUT_ERROR
    meta = report["metadata"]
    print(f"完成：{meta['input_rows']} 条记录，{meta['scored_rows']} 条已评分，"
          f"{meta['insufficient_data_rows']} 条数据不足。输出：{output_path.name}")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
