#!/usr/bin/env python3
"""Cash-flow warning analysis for a restaurant store.

Core analysis is stdlib-only (.csv/.json input, JSON summary out).
.xlsx output needs openpyxl and .docx output needs python-docx; if a
requested optional library is missing the script exits with code 2 and
says what to install instead of writing a placeholder file.

Risk grading is rule-based and declared in the output (see
scripts/config.py RISK_RULES and references/methodology.md):
  red    - minimum balance < 0, or projected minimum (with planned
           payments) over the horizon < 0
  yellow - minimum/ending balance below the safety buffer, or >= 40% of
           days net-negative, or last-7-days total net < 0
  green  - none of the above (only claimable when a balance is known)
When no balance column and no --opening-balance are given, only the
flow trend is judged and the output says so; it never invents a balance.

Usage:
    python scripts/executor.py --input examples/cashflow_sample.csv --output-dir out
    python scripts/executor.py --input cashflow.csv --planned examples/planned_payments.csv --formats json,xlsx,docx --output-dir out

Exit codes: 0 = done, 1 = no usable rows / empty input,
2 = missing file, unsupported format, or missing optional dependency.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean, median

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from config import (
        CATEGORY_ACTIONS,
        DEFAULT_HORIZON_DAYS,
        DEFAULT_SAFETY_BUFFER,
        FIELD_ALIASES,
        PLANNED_FIELD_ALIASES,
    )
except Exception:  # pragma: no cover - fallback if run outside scripts/
    DEFAULT_HORIZON_DAYS = 14
    DEFAULT_SAFETY_BUFFER = 5000.0
    FIELD_ALIASES = {"date": ["date", "日期"], "store": ["store", "门店"],
                     "category": ["category", "类目"], "inflow": ["inflow", "现金流入", "收入"],
                     "outflow": ["outflow", "现金流出", "支出"], "balance": ["balance", "余额", "期末余额"],
                     "note": ["note", "备注"]}
    PLANNED_FIELD_ALIASES = {"date": ["date", "due_date", "到期日", "日期"],
                             "amount": ["amount", "金额", "计划金额"], "category": ["category", "类目"],
                             "note": ["note", "备注"]}
    CATEGORY_ACTIONS = {}


def _map_columns(columns, aliases):
    lower = {str(c).strip().lower(): c for c in columns}
    mapping = {}
    for canonical, options in aliases.items():
        for alias in options:
            if alias.lower() in lower:
                mapping[canonical] = lower[alias.lower()]
                break
    return mapping


def _parse_date(value):
    text = str(value or "").strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _parse_amount(value):
    text = str(value or "").strip().replace(",", "").replace("¥", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def load_rows(path: Path):
    """Return (rows, columns). Supports .csv and .json exports."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                raise ValueError("CSV文件无表头")
            rows = [dict(r) for r in reader if any((v or "").strip() for v in r.values() if v is not None)]
            return rows, list(reader.fieldnames)
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict):
            data = data.get("cashflow") or data.get("planned") or data.get("data") or data.get("rows") or []
        if not isinstance(data, list):
            raise ValueError("JSON应为列表或含 cashflow/planned/data/rows 列表的对象")
        columns = list(data[0].keys()) if data and isinstance(data[0], dict) else []
        return [dict(r) for r in data], columns
    raise ValueError(f"不支持的格式: {suffix or '(无扩展名)'}，请使用 .csv/.json（.xlsx请先另存为.csv）")


def normalize(rows, columns):
    """Aggregate flow rows into daily records. Returns (daily, meta, raw_rows)."""
    mapping = _map_columns(columns, FIELD_ALIASES)
    missing = [f for f in ("date", "inflow", "outflow") if f not in mapping]
    if missing:
        raise ValueError(f"缺少必需字段: {missing}（accepted 见 scripts/config.py FIELD_ALIASES），实际列: {columns}")

    by_day, skipped = {}, 0
    raw_rows = []
    category_out, category_in = Counter(), Counter()
    for raw in rows:
        day = _parse_date(raw.get(mapping["date"], ""))
        inflow = _parse_amount(raw.get(mapping.get("inflow", ""), ""))
        outflow = _parse_amount(raw.get(mapping.get("outflow", ""), ""))
        if day is None or inflow is None or outflow is None:
            skipped += 1
            continue
        category = str(raw.get(mapping.get("category", ""), "") or "").strip() or "未分类"
        store = str(raw.get(mapping.get("store", ""), "") or "").strip()
        balance = _parse_amount(raw.get(mapping["balance"], "")) if "balance" in mapping else None
        note = str(raw.get(mapping.get("note", ""), "") or "").strip()
        raw_rows.append({
            "date": day.isoformat(), "store": store, "category": category,
            "inflow": inflow, "outflow": outflow, "balance": balance, "note": note,
        })
        category_in[category] += inflow
        category_out[category] += outflow
        entry = by_day.setdefault(day, {"date": day.isoformat(), "inflow": 0.0, "outflow": 0.0, "balance": None, "stores": set()})
        entry["inflow"] += inflow
        entry["outflow"] += outflow
        if balance is not None:
            entry["balance"] = balance
        if store:
            entry["stores"].add(store)

    daily = []
    for day in sorted(by_day):
        e = by_day[day]
        daily.append({
            "date": e["date"], "store": "、".join(sorted(e["stores"])),
            "inflow": round(e["inflow"], 2), "outflow": round(e["outflow"], 2),
            "net": round(e["inflow"] - e["outflow"], 2), "balance": e["balance"],
        })
    meta = {
        "total_rows": len(rows),
        "usable_rows": len(raw_rows),
        "skipped_unparseable": skipped,
        "day_count": len(daily),
        "date_range": [daily[0]["date"], daily[-1]["date"]] if daily else [],
        "has_balance_column": "balance" in mapping,
        "by_category_inflow": {k: round(v, 2) for k, v in category_in.most_common()},
        "by_category_outflow": {k: round(v, 2) for k, v in category_out.most_common()},
    }
    return daily, meta, raw_rows


def load_planned(path: Path):
    rows, columns = load_rows(path)
    mapping = _map_columns(columns, PLANNED_FIELD_ALIASES)
    if "date" not in mapping or "amount" not in mapping:
        raise ValueError(f"计划支出文件缺少必需字段 date/amount，实际列: {columns}")
    planned = []
    for raw in rows:
        day = _parse_date(raw.get(mapping["date"], ""))
        amount = _parse_amount(raw.get(mapping.get("amount", ""), ""))
        if day is None or amount is None:
            continue
        planned.append({
            "date": day.isoformat(),
            "amount": round(abs(amount), 2),
            "category": str(raw.get(mapping.get("category", ""), "") or "").strip() or "未分类",
            "note": str(raw.get(mapping.get("note", ""), "") or "").strip(),
        })
    return sorted(planned, key=lambda r: (r["date"], r["category"]))


def _iqr_outliers(daily, field="outflow"):
    values = sorted(d[field] for d in daily)
    if len(values) < 4:
        return []
    def quantile(p):
        idx = p * (len(values) - 1)
        lo, hi = int(idx), min(int(idx) + 1, len(values) - 1)
        frac = idx - lo
        return values[lo] * (1 - frac) + values[hi] * frac
    q1, q3 = quantile(0.25), quantile(0.75)
    iqr = q3 - q1
    upper = q3 + 1.5 * iqr
    return [{"date": d["date"], field: d[field], "upper_bound": round(upper, 2)}
            for d in daily if d[field] > upper]


def _category_action(category):
    for keyword, action in CATEGORY_ACTIONS.items():
        if keyword in category:
            return action
    return "逐项复核该类目最近两周的金额与到期日，确认是否为一次性支出并单列"


def analyze(daily, meta, opening_balance=None, safety_buffer=DEFAULT_SAFETY_BUFFER,
            horizon=DEFAULT_HORIZON_DAYS, planned=None):
    planned = planned or []
    total_in = round(sum(d["inflow"] for d in daily), 2)
    total_out = round(sum(d["outflow"] for d in daily), 2)
    nets = [d["net"] for d in daily]
    negative_days = [d for d in daily if d["net"] < 0]
    last7_net = round(sum(d["net"] for d in daily[-7:]), 2) if daily else 0.0
    prior7_net = round(sum(d["net"] for d in daily[-14:-7]), 2) if len(daily) >= 14 else None

    # Balance path: prefer reported balances; fall back to opening + cum net.
    balance_known = any(d["balance"] is not None for d in daily) or opening_balance is not None
    balance_path, running = [], opening_balance
    for d in daily:
        if d["balance"] is not None:
            running = d["balance"]
        elif running is not None:
            running = round(running + d["net"], 2)
        balance_path.append({"date": d["date"], "net": d["net"], "balance": running})
    balances = [p["balance"] for p in balance_path if p["balance"] is not None]
    min_balance = min(balances) if balances else None
    ending_balance = balances[-1] if balances else None

    # Projection: median daily net is robust to one-off large payments;
    # planned dues inside the horizon are subtracted on their due dates.
    reasons, projected_min = [], None
    if balances and daily:
        baseline = median(nets)
        last_day = datetime.strptime(daily[-1]["date"], "%Y-%m-%d").date()
        due_by_day = defaultdict(float)
        for p in planned:
            due = datetime.strptime(p["date"], "%Y-%m-%d").date()
            if last_day < due <= last_day + timedelta(days=horizon):
                due_by_day[due] += p["amount"]
        running_proj, projected_min = ending_balance, ending_balance
        proj_rows = []
        for offset in range(1, horizon + 1):
            day = last_day + timedelta(days=offset)
            running_proj = round(running_proj + baseline - due_by_day.get(day, 0.0), 2)
            projected_min = min(projected_min, running_proj)
            proj_rows.append({"date": day.isoformat(), "planned_outflow": due_by_day.get(day, 0.0),
                              "projected_balance": running_proj})
    else:
        baseline, proj_rows = None, []

    neg_share = round(len(negative_days) / len(daily) * 100, 1) if daily else 0.0
    if min_balance is not None and min_balance < 0:
        reasons.append(f"期间最低余额 {min_balance:.2f} < 0，已出现资不抵付时点")
    if projected_min is not None and projected_min < 0:
        reasons.append(f"未来 {horizon} 天预测最低余额 {projected_min:.2f} < 0（中位数日净 {baseline:.2f}" +
                       ("，含计划支出" if planned else "，未含计划支出") + "）")
    if min_balance is not None and 0 <= min_balance < safety_buffer:
        reasons.append(f"期间最低余额 {min_balance:.2f} 低于安全缓冲 {safety_buffer:.2f}")
    if ending_balance is not None and 0 <= ending_balance < safety_buffer and ending_balance != min_balance:
        reasons.append(f"期末余额 {ending_balance:.2f} 低于安全缓冲 {safety_buffer:.2f}")
    if neg_share >= 40:
        reasons.append(f"负净现金流天数占比 {neg_share}% >= 40%（{len(negative_days)}/{len(daily)} 天）")
    if daily and last7_net < 0:
        reasons.append(f"最近7天合计净现金流 {last7_net:.2f} < 0")

    if (min_balance is not None and min_balance < 0) or (projected_min is not None and projected_min < 0):
        level = "red"
    elif reasons:
        level = "yellow"
    elif balance_known:
        level = "green"
    else:
        level = "yellow"
        reasons.append("未提供余额列且未给期初余额，无法判断可支付余额；仅按流量趋势判为需关注，不得断言资金充足")

    outliers = _iqr_outliers(daily)
    recommendations = []
    if level in ("red", "yellow"):
        recommendations.append({
            "action": "先排未来两周到期支出日历（工资/租金/税费/采购），与预计回款逐日对齐并预留安全缓冲",
            "owner": "店长", "due": "本周内", "acceptance": "日历中每个到期日都有对应的已确认回款或缓冲余额，不出现同日大额叠加无安排"})
    for row in outliers[:3]:
        recommendations.append({
            "action": f"复核 {row['date']} 大额流出 {row['outflow']:.2f}（超过IQR上界 {row['upper_bound']:.2f}）：确认是否一次性支出并单列标注",
            "owner": "店长", "due": "3天内", "acceptance": "该笔支出已标注经常性/非经常性，非经常性支出不进入日常日均判断"})
    for category, amount in Counter(meta["by_category_outflow"]).most_common(2):
        if total_out and amount / total_out >= 0.3:
            recommendations.append({
                "action": f"{category} 占总流出 {amount / total_out * 100:.1f}%：{_category_action(category)}",
                "owner": "店长", "due": "两周内", "acceptance": "已确认该类目的结算周期/到期日规律，并与回款滞后天数对账留痕"})
    if last7_net < 0 and level != "green":
        recommendations.append({
            "action": "对最近7天净现金流为负做5Why：区分结构性亏损（日日为负）与时点错配（大额到期集中），不得只写结论",
            "owner": "店长", "due": "3天内", "acceptance": "5Why 结论落到一篇可验证证据（排班/采购单/结算单/到期通知），并给出对应改法"})

    return {
        "totals": {"inflow": total_in, "outflow": total_out, "net": round(total_in - total_out, 2),
                   "avg_daily_net": round(mean(nets), 2) if nets else 0.0,
                   "median_daily_net": round(median(nets), 2) if nets else 0.0,
                   "last7_net": last7_net, "prior7_net": prior7_net},
        "negative_days": {"count": len(negative_days), "share_percent": neg_share,
                          "dates": [d["date"] for d in negative_days]},
        "balance": {"known": balance_known, "source": ("reported balances" if any(d["balance"] is not None for d in daily)
                                                       else "opening_balance + cumulative net" if opening_balance is not None else "unknown"),
                    "min_balance": min_balance, "ending_balance": ending_balance, "path": balance_path},
        "outflow_outliers_iqr": outliers,
        "projection": {"horizon_days": horizon, "baseline_median_daily_net": baseline,
                       "planned_in_horizon": [p for p in planned if proj_rows and p["date"] <= proj_rows[-1]["date"]],
                       "projected_min_balance": projected_min, "daily": proj_rows},
        "risk": {"level": level, "safety_buffer": safety_buffer, "reasons": reasons},
        "recommendations": recommendations,
    }


def write_xlsx(summary, daily, raw_rows, output_path: Path):
    try:
        from openpyxl import Workbook
    except ImportError as exc:
        raise RuntimeError("缺少 openpyxl，无法生成 .xlsx；请先安装 openpyxl，或改用 --formats json") from exc
    wb = Workbook()
    ws = wb.active
    ws.title = "概览"
    ws.append(["指标", "值"])
    for key, value in summary["meta"].items():
        if isinstance(value, (dict, list)):
            value = json.dumps(value, ensure_ascii=False)
        ws.append([key, value])
    ws.append(["总流入", summary["analysis"]["totals"]["inflow"]])
    ws.append(["总流出", summary["analysis"]["totals"]["outflow"]])
    ws.append(["期间净现金流", summary["analysis"]["totals"]["net"]])
    ws.append(["风险等级", summary["analysis"]["risk"]["level"]])
    ws.append(["风险触发原因", "；".join(summary["analysis"]["risk"]["reasons"])])

    ws = wb.create_sheet("每日汇总")
    ws.append(["日期", "门店", "现金流入", "现金流出", "净现金流", "期末余额"])
    for d in daily:
        ws.append([d["date"], d["store"], d["inflow"], d["outflow"], d["net"], d["balance"]])

    ws = wb.create_sheet("分类汇总")
    ws.append(["类目", "流入合计", "流出合计"])
    cats = set(summary["meta"]["by_category_inflow"]) | set(summary["meta"]["by_category_outflow"])
    for c in sorted(cats):
        ws.append([c, summary["meta"]["by_category_inflow"].get(c, 0), summary["meta"]["by_category_outflow"].get(c, 0)])

    ws = wb.create_sheet("风险与建议")
    ws.append(["风险等级", "触发原因", "行动项", "责任人", "时限", "验收标准"])
    for rec in summary["analysis"]["recommendations"]:
        ws.append([summary["analysis"]["risk"]["level"], "；".join(summary["analysis"]["risk"]["reasons"]),
                   rec["action"], rec["owner"], rec["due"], rec["acceptance"]])

    ws = wb.create_sheet("原始数据")
    ws.append(["日期", "门店", "类目", "现金流入", "现金流出", "期末余额", "备注"])
    for r in raw_rows:
        ws.append([r["date"], r["store"], r["category"], r["inflow"], r["outflow"], r["balance"], r["note"]])
    wb.save(output_path)
    return str(output_path)


def write_docx(summary, output_path: Path):
    try:
        import docx
    except ImportError as exc:
        raise RuntimeError("缺少 python-docx，无法生成 .docx；请先安装 python-docx，或改用 --formats json") from exc
    document = docx.Document()
    document.add_heading("现金流预警与短期改善报告", level=1)
    meta, analysis = summary["meta"], summary["analysis"]
    document.add_paragraph(f"数据期间：{meta['date_range']}，共 {meta['day_count']} 天（{meta['usable_rows']} 行可用，"
                           f"跳过 {meta['skipped_unparseable']} 行无法解析）。余额口径：{analysis['balance']['source']}。")
    document.add_heading("执行摘要", level=2)
    document.add_paragraph(f"风险等级：{analysis['risk']['level']}（安全缓冲 {analysis['risk']['safety_buffer']:.2f}）。")
    for reason in analysis["risk"]["reasons"]:
        document.add_paragraph(reason, style="List Bullet")
    document.add_heading("关键指标", level=2)
    totals = analysis["totals"]
    document.add_paragraph(f"总流入 {totals['inflow']:.2f}，总流出 {totals['outflow']:.2f}，期间净现金流 {totals['net']:.2f}；"
                           f"最近7天净 {totals['last7_net']:.2f}。负净天数 {analysis['negative_days']['count']} 天"
                           f"（{analysis['negative_days']['share_percent']}%）。")
    document.add_heading("改进建议与跟踪", level=2)
    for rec in analysis["recommendations"]:
        document.add_paragraph(f"{rec['action']}（责任人：{rec['owner']}；时限：{rec['due']}；验收：{rec['acceptance']}）",
                               style="List Bullet")
    document.add_heading("局限与下一步", level=2)
    document.add_paragraph("预测以中位数日净现金流为基线并显式扣减计划支出到期日；未提供计划支出、期初余额或"
                           "余额列时，结论仅覆盖已有口径，不得外推为可支付余额充足。营业额不等于现金流入，"
                           "外卖平台结算滞后与会员储值预收须单列对账。")
    document.save(str(output_path))
    return str(output_path)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Analyze restaurant cash flow and grade warning risk.")
    parser.add_argument("--input", required=True, help="Cash-flow file (.csv/.json), e.g. examples/cashflow_sample.csv")
    parser.add_argument("--planned", help="Optional planned-payment file (.csv/.json) with date/amount columns")
    parser.add_argument("--opening-balance", type=float, help="Opening balance, only used when the file has no balance column")
    parser.add_argument("--safety-buffer", type=float, default=DEFAULT_SAFETY_BUFFER,
                        help=f"Liquidity buffer for yellow grading (default: {DEFAULT_SAFETY_BUFFER})")
    parser.add_argument("--horizon", type=int, default=DEFAULT_HORIZON_DAYS,
                        help=f"Projection horizon in days (default: {DEFAULT_HORIZON_DAYS})")
    parser.add_argument("--output-dir", default="out", help="Output directory (default: out)")
    parser.add_argument("--formats", default="json,xlsx,docx", help="Comma list: json,xlsx,docx (default: json,xlsx,docx)")
    args = parser.parse_args(argv)

    path = Path(args.input)
    if not path.is_file():
        print(f"error: 文件不存在: {args.input}", file=sys.stderr)
        return 2
    if args.planned and not Path(args.planned).is_file():
        print(f"error: 计划支出文件不存在: {args.planned}", file=sys.stderr)
        return 2
    try:
        rows, columns = load_rows(path)
        daily, meta, raw_rows = normalize(rows, columns)
        planned = load_planned(Path(args.planned)) if args.planned else []
    except Exception as exc:
        print(f"error: 无法读取/识别输入: {exc}", file=sys.stderr)
        return 2

    if not daily:
        print(json.dumps({"meta": meta, "error": "无可用数据行（日期/流入/流出无法解析），请检查字段与格式"}, ensure_ascii=False, indent=2))
        return 1

    summary = {"meta": meta, "analysis": analyze(
        daily, meta, opening_balance=args.opening_balance,
        safety_buffer=args.safety_buffer, horizon=args.horizon, planned=planned)}

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    formats = [f.strip().lower() for f in args.formats.split(",") if f.strip()]
    outputs = []
    try:
        if "json" in formats:
            json_path = out_dir / "cashflow_analysis.json"
            json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
            outputs.append(str(json_path))
        if "xlsx" in formats:
            outputs.append(write_xlsx(summary, daily, raw_rows, out_dir / "cashflow_report.xlsx"))
        if "docx" in formats:
            outputs.append(write_docx(summary, out_dir / "cashflow_report.docx"))
    except (RuntimeError, OSError, ValueError) as exc:
        print(f"error: 输出生成失败: {exc}", file=sys.stderr)
        return 2

    # Output verification: every claimed output must exist and be non-empty.
    for produced in outputs:
        if not Path(produced).is_file() or Path(produced).stat().st_size == 0:
            print(f"error: 输出文件缺失或为空: {produced}", file=sys.stderr)
            return 2

    print(json.dumps({"meta": meta, "totals": summary["analysis"]["totals"],
                      "risk": summary["analysis"]["risk"],
                      "outputs": outputs}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
