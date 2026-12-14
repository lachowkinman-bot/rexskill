#!/usr/bin/env python3
"""Generate a restaurant holiday-peak emergency plan from an hourly forecast CSV.

Standard-library only. Deterministic calculations are limited to the peak-hour
and staffing-gap arithmetic documented in references/formulas.md; every
assumption is echoed in the generated plan and in run_summary.json.

Exit codes:
  0  plan, checklist and summary written and re-read successfully
  1  output verification or I/O failure while writing outputs
  2  input error (missing/invalid argument, unreadable or malformed CSV)
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

REQUIRED_COLUMNS = ["hour", "expected_guests", "staff_on_duty", "seats"]

# Scenario playbooks: (immediate actions, do-not-do, escalation roles).
# Life-safety scenarios put evacuation/alarm first; no document work precedes it.
PLAYBOOKS = {
    "crowd_surge": (
        [
            "班前会确认峰值时段、等位区容量和限流触发值，现场指挥统一口径播报预计等待时长。",
            "在触发值前加开等位登记/点单窗口，并把缺员岗位按优先级补位（收银与出餐先于非紧急工种）。",
            "达到门店自设的等位上限时启动限流：分时引导、暂停新增等位并告知预计恢复时间，不无限接单。",
            "等位区设置饮水、洗手间指引和老人/儿童优先座位安排，专人巡查通道不被行李和桌椅堵塞。",
        ],
        ["不要只排队不播报；不要让等位客人堵住消防通道；不要靠延后下班硬扛而不触发召回替补。"],
        ["现场指挥", "等位区负责人", "店长"],
    ),
    "power_outage": (
        [
            "确认停电范围并记录断电时刻，检查应急照明和疏散指示是否可用。",
            "冷链设备保持关门，记录开始温度和恢复供电时间；温度记录缺失时按门店食品安全制度处置库存并向负责人报告，不自行决定继续售卖存疑食品。",
            "收银切换离线流程（离线收银或双人复核的手工单），启用备用网络/热点前先确认不影响消防与监控系统。",
            "联系物业或供电方确认恢复时间，按预定顺序重启网关、收银、厨房设备，避免同时启动造成跳闸。",
        ],
        ["不要在黑暗中搬运热油或进行带电检修；不要反复开关冷链设备门测温；不要让客人滞留在无应急照明的区域。"],
        ["店长", "物业/供电联系人", "冷链负责人"],
    ),
    "gas_leak": (
        [
            "立即疏散客人到室外安全距离，清点人数；拨打 119 并向门店负责人和燃气公司报告。",
            "仅在确保人身安全且熟悉阀门位置时关闭气源；不要开关电器、不要使用明火、不要在泄漏区域使用电话拍照。",
            "在室外集合点清点员工和客人，等待消防/燃气专业人员确认安全后才恢复营业。",
        ],
        ["不要先拍照发群再疏散；不要返回泄漏区域取私人物品；不要自行嗅探定位泄漏点。"],
        ["现场指挥", "消防 119", "燃气公司", "店长"],
    ),
    "fire": (
        [
            "发现明火立即报警 119 并启动疏散，关闭火源所在区域门窗以减缓火势（如不延误逃生）。",
            "灭火器仅用于初期小火且必须保证逃生退路；火势或烟雾不可控时立即撤离，不恋战。",
            "到室外集合点按名单清点人数，任何人不得返回火场；配合消防处置后由负责人决定恢复营业。",
        ],
        ["不要使用电梯逃生；不要返回取物；不要把未确认熄灭的火源当作已处置。"],
        ["现场指挥", "消防 119", "店长"],
    ),
    "food_safety": (
        [
            "立即停售并隔离可疑批次食品和同批次原料，贴标记录隔离时间和操作人。",
            "留存留样和相关记录（不外传猜测性结论），由店长按门店制度和当地要求报告并配合检查。",
            "排查同源批次是否已售出，准备面向客人的统一说明口径；未经负责人确认不恢复该批次售卖。",
        ],
        ["不要销毁证据；不要对外发布未经确认的责任结论；不要在隔离完成前继续售卖同批次食品。"],
        ["店长", "食品安全负责人", "总部/属地主管部门联系人"],
    ),
    "staff_shortage": (
        [
            "按岗位优先级合并：收银/出餐/食品安全关键岗不得空缺，非关键工种可延后或合并。",
            "触发门店自设阈值时限流或暂停部分接单，并向已等位客人说明预计时长和选择权。",
            "从替补名单按顺序召回（每岗至少两人），记录召回确认时间和到岗时间；替补联系不上立即升级店长。",
        ],
        ["不要让未培训人员独立操作燃气、油炸或切片设备；不要靠取消休息硬扛整段高峰而不记录。"],
        ["店长", "排班负责人", "各岗位替补"],
    ),
    "pos_outage": (
        [
            "切换离线收银或手工单流程，双人复核金额并留存手工单据；告知客人结账方式变化。",
            "记录故障开始时间、已结与未结订单数，联系收银系统服务商并保留工单号。",
            "网络/系统恢复后按订单号逐笔对账，避免重复结账和漏单；对账完成前不删除故障时段记录。",
        ],
        ["不要口头报账无记录；不要让同一笔订单在离线和在线各结一次；不要在故障时段私下使用个人码收款。"],
        ["店长", "收银负责人", "系统服务商"],
    ),
    "water_supply": (
        [
            "确认停水范围和预计恢复时间，暂停需要大量用水的新订单并告知客人。",
            "食品处理用水不足时停止相关加工；饮用水和洗手用水按门店制度安排，不使用非饮用水替代。",
            "联系物业确认恢复时间，恢复后先冲洗管路并检查水质异常，再逐步恢复营业。",
        ],
        ["不要用不达标水源洗菜洗手；不要在无水情况下继续出餐并假设可事后补洗。"],
        ["店长", "物业联系人", "厨房负责人"],
    ),
    "medical": (
        [
            "立即拨打 120 并派人到门口引导急救人员；确认急救箱/AED 位置（预案中填写实际位置，不要假设）。",
            "让专业人员处置伤病者，员工只做力所能及的协助并保护现场隐私，不围观拍摄。",
            "记录事件时间、处置经过和交接对象，由店长后续跟进并安排复盘。",
        ],
        ["不要自行搬动疑似骨折或意识不清者（急救培训允许的情形除外）；不要发布伤者个人信息。"],
        ["现场指挥", "120", "店长"],
    ),
    "severe_weather": (
        [
            "店长确认气象预警等级和门店位置风险（积水、招牌、外摆设施），提前收起外摆防风防坠。",
            "客流和配送受影响时调整营业安排并在门口/线上同步告知，不让客人冒大雨在外等位。",
            "强风暴雨时段暂停外摆和门口引导，人员留在室内安全区域并检查漏水和用电安全。",
        ],
        ["不要在强风时固定招牌或外摆设施；不要让员工到积水严重区域配送。"],
        ["店长", "物业联系人"],
    ),
    "supplier_delay": (
        [
            "核对受影响食材和可售卖替代菜单，优先保证已预订和在售订单，并向客人说明售罄品类。",
            "联系供应商确认到货时间和确定性，不把未确认到货时间当作承诺告知客人。",
            "更新当日菜单和线上售卖品类，关闭已售罄品项的下单入口，避免超卖。",
        ],
        ["不要用过期或来源不明的食材替代；不要继续接已无库存品项的订单。"],
        ["店长", "采购负责人", "厨房负责人"],
    ),
    "complaint_surge": (
        [
            "设立统一投诉登记和安抚口径，先处理人身安全和食品安全类投诉并升级店长。",
            "记录投诉类型和等位/出餐时长，判断是否由排队、缺员或设备故障引起并联动对应预案。",
            "高峰后按类型复盘并给出可验证的改进项，不以单次赔付替代流程修复。",
        ],
        ["不要与客人争吵或在公开场合争论责任；不要删除投诉记录。"],
        ["店长", "值班经理"],
    ),
}

SEVERITY_BY_SCENARIO = {
    "gas_leak": "L3 生命安全级（先疏散报警，后处置）",
    "fire": "L3 生命安全级（先疏散报警，后处置）",
    "food_safety": "L3 健康安全级（停售隔离并报告）",
    "medical": "L3 健康安全级（呼叫 120 并协助急救）",
    "power_outage": "L2 设备与食品安全级（冷链和离线收银并行）",
    "water_supply": "L2 设备与食品安全级",
    "pos_outage": "L2 交易中断级（离线收银并记录对账）",
    "crowd_surge": "L1 客流高峰级（按缺员和等位阈值升级）",
    "staff_shortage": "L1/L2 人员级（按缺员程度升级）",
    "severe_weather": "L1/L2 环境级（按预警等级升级）",
    "supplier_delay": "L1 供应级",
    "complaint_surge": "L1 客诉级（安全类投诉除外）",
}


def fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 2


def parse_int(value: str, line_no: int, field: str) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        raise ValueError(f"line {line_no}: field '{field}' must be an integer, got {value!r}") from None


def load_forecast(path: Path):
    if not path.is_file():
        raise FileNotFoundError(f"input file not found: {path.as_posix()}")
    rows = []
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError("input CSV has no header row")
        missing = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
        if missing:
            raise ValueError(f"input CSV is missing required column(s): {', '.join(missing)}")
        for line_no, row in enumerate(reader, start=2):
            if all(v in (None, "") for v in row.values()):
                continue
            seats = parse_int(row["seats"], line_no, "seats")
            rows.append(
                {
                    "hour": str(row["hour"]).strip(),
                    "expected_guests": parse_int(row["expected_guests"], line_no, "expected_guests"),
                    "staff_on_duty": parse_int(row["staff_on_duty"], line_no, "staff_on_duty"),
                    "seats": seats,
                }
            )
    if not rows:
        raise ValueError("input CSV contains no data rows")
    for row in rows:
        if row["expected_guests"] < 0 or row["staff_on_duty"] < 0 or row["seats"] <= 0:
            raise ValueError(f"invalid values in row for hour {row['hour']!r}: guests/staff must be >= 0 and seats > 0")
    seat_values = sorted({row["seats"] for row in rows})
    if len(seat_values) != 1:
        raise ValueError(f"column 'seats' must be constant across rows, got {seat_values}; ask the user to confirm seat count")
    return rows


def build_outputs(rows, scenario, store_name, date_label, capacity_per_staff_hour):
    peak = max(rows, key=lambda r: r["expected_guests"])
    seats = rows[0]["seats"]
    required_staff = math.ceil(peak["expected_guests"] / capacity_per_staff_hour)
    gap = max(0, required_staff - peak["staff_on_duty"])
    pressure = peak["expected_guests"] / seats
    total_guests = sum(r["expected_guests"] for r in rows)
    actions, donts, escalation = PLAYBOOKS[scenario]
    severity = SEVERITY_BY_SCENARIO[scenario]
    assumptions = [
        f"客流来自输入 CSV 的 expected_guests 字段（共 {len(rows)} 个时段），未自行预测或修正。",
        f"每名一线员工每小时服务能力按 {capacity_per_staff_hour} 位客人计算（命令行参数给定，须由门店按实际工种校准）。",
        f"座位数按输入 CSV 的 seats 字段（{seats} 座）计算每座位客流，不代表翻台率。",
        "严重程度和升级阈值为预案内建议值，上线前须由店长按门店实际确认并回填。",
    ]
    plan_lines = [
        f"# {store_name} 节假日高峰应急预案",
        "",
        f"- 日期：{date_label}",
        f"- 场景：{scenario}",
        f"- 严重程度：{severity}",
        "",
        "## 场景与严重程度",
        "",
        f"- 峰值时段：{peak['hour']}，预计客流 {peak['expected_guests']} 位。",
        f"- 全时段预计客流合计：{total_guests} 位（{len(rows)} 个时段）。",
        f"- 峰值每座位客流：{pressure:.2f} 位/座/小时（预计客流除以座位数）。",
        f"- 峰值在岗：{peak['staff_on_duty']} 人；按服务能力推算需 {required_staff} 人；缺口 {gap} 人。",
        "",
        "### 行动顺序",
        "",
    ]
    plan_lines += [f"{i}. {a}" for i, a in enumerate(actions, start=1)]
    plan_lines += ["", "## 禁止事项", ""]
    plan_lines += [f"- {d}" for d in donts]
    plan_lines += [
        "",
        "## 岗位与替补",
        "",
        "| 角色 | 主责 | 替补（待回填姓名/电话） |",
        "|---|---|---|",
        "| 现场指挥 | 店长/值班经理 | 待确认：填写替补姓名 |",
        "| 收银与等位 | 收银负责人 | 待确认：填写替补姓名 |",
        "| 厨房与食品安全 | 厨房负责人 | 待确认：填写替补姓名 |",
        "| 后勤与设备 | 后勤负责人 | 待确认：填写替补姓名 |",
        "",
        f"峰值时段若缺口为 {gap} 人，按时段表在班前会前完成召回确认；每个关键岗位至少两人，未回填替补前本预案不得视为可执行稿。",
        "",
        "## 升级阈值",
        "",
        f"- 缺员缺口达到 {gap} 人或峰值每座位客流超过门店确认值时，现场指挥启动召回和限流。",
        "- 出现 L3 场景（火情、燃气泄漏、食品安全、医疗）时不等待阈值，立即按行动顺序升级。",
        f"- 升级联系对象：{'、'.join(escalation)}。每位联系人须准备主责和替补各一人，并保留电话离线备份。",
        "",
        "## 通讯与离线联系",
        "",
        "- 纸质通讯录（主责+替补电话）保留在收银台和店长办公室；网络中断时用纸质版，不依赖在线文档。",
        "- 在此回填物业、消防报警、燃气、供电和系统服务商的实际联系方式，缺项标记为待确认并在上线前补齐。",
        "",
        "## 假设与待确认",
        "",
    ]
    plan_lines += [f"- {a}" for a in assumptions]
    plan_lines += [
        "",
        "## 复盘",
        "",
        "- 高峰结束后 24 小时内复盘：实际客流、缺员、触发的阈值、未回填的替补和通讯缺项。",
        "- 复盘结论回写本预案的阈值和替补名单；同类事件未复盘前，不得把本稿当作已验证预案复用。",
        "",
    ]
    checklist_rows = [
        {"触发条件": "班前会", "行动": "确认峰值时段、缺口和限流触发值", "负责人角色": "现场指挥", "替补角色": "值班经理", "时限": "高峰前", "状态": ""},
        {"触发条件": "峰值缺口>0", "行动": f"按替补名单顺序召回 {gap} 人并记录到岗时间", "负责人角色": "排班负责人", "替补角色": "店长", "时限": "缺口出现时", "状态": ""},
        {"触发条件": f"场景 {scenario} 发生", "行动": actions[0], "负责人角色": escalation[0], "替补角色": escalation[-1], "时限": "立即", "状态": ""},
        {"触发条件": "事件结束后 24 小时内", "行动": "按复盘清单回写阈值、替补和通讯缺项", "负责人角色": "店长", "替补角色": "现场指挥", "时限": "24 小时内", "状态": ""},
    ]
    summary = {
        "scenario": scenario,
        "store_name": store_name,
        "date": date_label,
        "input_rows": len(rows),
        "peak_hour": peak["hour"],
        "peak_expected_guests": peak["expected_guests"],
        "peak_staff_on_duty": peak["staff_on_duty"],
        "seats": seats,
        "capacity_per_staff_hour_assumption": capacity_per_staff_hour,
        "required_staff_at_peak": required_staff,
        "staff_gap_at_peak": gap,
        "peak_guests_per_seat": round(pressure, 4),
        "total_expected_guests": total_guests,
        "severity": severity,
        "assumptions": assumptions,
    }
    return "\n".join(plan_lines), checklist_rows, summary


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="CSV with hour,expected_guests,staff_on_duty,seats")
    parser.add_argument("--scenario", required=True, choices=sorted(PLAYBOOKS), help="emergency scenario")
    parser.add_argument("--output-dir", required=True, help="directory for emergency_plan.md, action_checklist.csv, run_summary.json")
    parser.add_argument("--store-name", default="未命名门店（待确认）", help="store label written into the plan; ask the user instead of guessing")
    parser.add_argument("--date", default="待确认", help="plan date label (YYYY-MM-DD recommended)")
    parser.add_argument("--capacity-per-staff-hour", type=int, default=20, help="assumed guests served per staff-hour (default 20; calibrate per store)")
    args = parser.parse_args(argv)
    if args.capacity_per_staff_hour <= 0:
        return fail("--capacity-per-staff-hour must be a positive integer")
    try:
        rows = load_forecast(Path(args.input))
    except (FileNotFoundError, ValueError, OSError) as exc:
        return fail(str(exc))
    plan_text, checklist_rows, summary = build_outputs(
        rows, args.scenario, args.store_name, args.date, args.capacity_per_staff_hour
    )
    output_dir = Path(args.output_dir)
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        plan_path = output_dir / "emergency_plan.md"
        checklist_path = output_dir / "action_checklist.csv"
        summary_path = output_dir / "run_summary.json"
        plan_path.write_text(plan_text, encoding="utf-8")
        with checklist_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["触发条件", "行动", "负责人角色", "替补角色", "时限", "状态"])
            writer.writeheader()
            writer.writerows(checklist_rows)
        summary["outputs"] = [plan_path.as_posix(), checklist_path.as_posix(), summary_path.as_posix()]
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        # Output verification: re-read every artifact and require key headings/content.
        for path in (plan_path, checklist_path, summary_path):
            if not path.is_file() or path.stat().st_size == 0:
                print(f"error: output verification failed for {path.as_posix()}", file=sys.stderr)
                return 1
        reread = plan_path.read_text(encoding="utf-8")
        for heading in ("## 场景与严重程度", "## 岗位与替补", "## 升级阈值", "## 通讯与离线联系", "## 复盘"):
            if heading not in reread:
                print(f"error: output verification failed; missing heading {heading!r}", file=sys.stderr)
                return 1
    except OSError as exc:
        print(f"error: failed to write outputs: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {plan_path.as_posix()}")
    print(f"wrote {checklist_path.as_posix()}")
    print(f"wrote {summary_path.as_posix()}")
    print(f"peak {summary['peak_hour']}: guests={summary['peak_expected_guests']} required_staff={summary['required_staff_at_peak']} gap={summary['staff_gap_at_peak']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
