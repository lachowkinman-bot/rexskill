#!/usr/bin/env python3
"""Predict tomorrow's ingredient purchase quantities for a single restaurant store.

Standard-library only. Reads a history CSV (daily ingredient usage) and an
optional stock snapshot CSV, then writes a purchase list that nets forecast
demand, safety stock and expected loss against on-hand and on-order stock,
rounded up to pack size / minimum order.

Exit codes: 0 success, 1 input/data validation failure, 2 argument error.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

DATE_ALIASES = {"date", "日期"}
INGREDIENT_ALIASES = {"ingredient", "食材", "食材名称"}
QUANTITY_ALIASES = {"quantity", "用量", "需求量", "数量"}
UNIT_ALIASES = {"unit", "单位"}
STOCK_ALIASES = {"current_stock", "当前库存", "库存", "库存数量"}
ON_ORDER_ALIASES = {"on_order", "在途", "在途数量", "已订未到"}
PACK_ALIASES = {"pack_size", "包装规格", "每包数量", "整包数量"}
SHELF_ALIASES = {"shelf_life_days", "保质期天数", "效期天数"}
MIN_ORDER_ALIASES = {"min_order", "最小采购量", "最小订购量"}


class PurchaseError(Exception):
    pass


def parse_date(value: str, where: str) -> date:
    text = (value or "").strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    try:
        return date.fromisoformat(text[:10])
    except ValueError as exc:
        raise PurchaseError(f"{where}: 日期无法解析 '{value}' (需要 YYYY-MM-DD)") from exc


def parse_float(value, where: str, default=None):
    if value is None or str(value).strip() == "":
        return default
    try:
        return float(str(value).strip())
    except ValueError as exc:
        raise PurchaseError(f"{where}: 数值无法解析 '{value}'") from exc


def canonical_fields(fieldnames, alias_groups):
    """Map canonical name -> actual header present, or None."""
    present = {}
    normalized = {str(f).strip(): f for f in (fieldnames or []) if f is not None}
    lower_map = {str(f).strip().lower(): f for f in (fieldnames or []) if f is not None}
    for canonical, aliases in alias_groups.items():
        for alias in aliases:
            if alias in normalized:
                present[canonical] = normalized[alias]
                break
            if alias.lower() in lower_map:
                present[canonical] = lower_map[alias.lower()]
                break
    return present


def read_csv_rows(path: Path, label: str):
    if not path.is_file():
        raise PurchaseError(f"{label}文件不存在: {path} (请检查 --input/--stock 参数传入的路径)")
    try:
        with path.open(encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames or all(not (f or "").strip() for f in reader.fieldnames):
                raise PurchaseError(f"{label}: 文件为空或无表头")
            rows = [r for r in reader if any((v or "").strip() for v in r.values() if v is not None)]
    except OSError as exc:
        raise PurchaseError(f"{label}: 读取失败: {exc}") from exc
    if not rows:
        raise PurchaseError(f"{label}: 无数据行")
    return reader.fieldnames, rows


def load_history(path: Path):
    fieldnames, rows = read_csv_rows(path, "历史用量")
    col = canonical_fields(fieldnames, {
        "date": DATE_ALIASES, "ingredient": INGREDIENT_ALIASES,
        "quantity": QUANTITY_ALIASES, "unit": UNIT_ALIASES,
    })
    missing = [c for c in ("date", "ingredient", "quantity", "unit") if c not in col]
    if missing:
        raise PurchaseError(
            "历史用量缺少必需列: " + ", ".join(missing)
            + " (需要 date/日期, ingredient/食材, quantity/用量, unit/单位)"
        )
    history: dict[str, list[tuple[date, float]]] = defaultdict(list)
    units: dict[str, set[str]] = defaultdict(set)
    seen: set[tuple[str, date]] = set()
    all_dates: set[date] = set()
    for i, row in enumerate(rows, start=2):
        where = f"历史用量第{i}行"
        ingredient = (row.get(col["ingredient"]) or "").strip()
        if not ingredient:
            raise PurchaseError(f"{where}: 食材名称为空")
        unit = (row.get(col["unit"]) or "").strip()
        if not unit:
            raise PurchaseError(f"{where}: 单位为空 ({ingredient})")
        qty = parse_float(row.get(col["quantity"]), f"{where} 用量")
        if qty is None or qty < 0:
            raise PurchaseError(f"{where}: 用量必须是非负数, 得到 '{row.get(col['quantity'])}'")
        day = parse_date(row.get(col["date"]), where)
        key = (ingredient, day)
        if key in seen:
            raise PurchaseError(f"{where}: 同一食材同一日期重复记录 ({ingredient} {day})")
        seen.add(key)
        history[ingredient].append((day, qty))
        units[ingredient].add(unit)
        all_dates.add(day)
    for ingredient, found in units.items():
        if len(found) > 1:
            raise PurchaseError(
                f"食材 '{ingredient}' 单位不一致: {sorted(found)}; "
                "请先统一单位 (如全部换算为 kg) 再计算, 不要混算"
            )
    for ingredient in history:
        history[ingredient].sort(key=lambda x: x[0])
    return history, {k: next(iter(v)) for k, v in units.items()}, all_dates


def load_stock(path: Path | None, history_units: dict[str, str]):
    if path is None:
        return {}, []
    fieldnames, rows = read_csv_rows(path, "库存快照")
    col = canonical_fields(fieldnames, {
        "ingredient": INGREDIENT_ALIASES, "current_stock": STOCK_ALIASES,
        "on_order": ON_ORDER_ALIASES, "unit": UNIT_ALIASES,
        "pack_size": PACK_ALIASES, "shelf_life_days": SHELF_ALIASES,
        "min_order": MIN_ORDER_ALIASES,
    })
    missing = [c for c in ("ingredient", "current_stock") if c not in col]
    if missing:
        raise PurchaseError(
            "库存快照缺少必需列: " + ", ".join(missing)
            + " (需要 ingredient/食材, current_stock/当前库存)"
        )
    stock: dict[str, dict] = {}
    warnings: list[str] = []
    for i, row in enumerate(rows, start=2):
        where = f"库存快照第{i}行"
        ingredient = (row.get(col["ingredient"]) or "").strip()
        if not ingredient:
            raise PurchaseError(f"{where}: 食材名称为空")
        if ingredient in stock:
            raise PurchaseError(f"{where}: 食材重复 ({ingredient})")
        current = parse_float(row.get(col["current_stock"]), f"{where} 当前库存")
        on_order = parse_float(row.get(col["on_order"]), f"{where} 在途", default=0.0) if "on_order" in col else 0.0
        pack = parse_float(row.get(col["pack_size"]), f"{where} 包装规格", default=None) if "pack_size" in col else None
        shelf_raw = parse_float(row.get(col["shelf_life_days"]), f"{where} 保质期天数", default=None) if "shelf_life_days" in col else None
        min_order = parse_float(row.get(col["min_order"]), f"{where} 最小采购量", default=None) if "min_order" in col else None
        unit = (row.get(col["unit"]) or "").strip() if "unit" in col else ""
        for name, val in (("当前库存", current), ("在途", on_order)):
            if val is None or val < 0:
                raise PurchaseError(f"{where}: {name}必须是非负数 ({ingredient})")
        if pack is not None and pack <= 0:
            raise PurchaseError(f"{where}: 包装规格必须大于0 ({ingredient})")
        if min_order is not None and min_order < 0:
            raise PurchaseError(f"{where}: 最小采购量不能为负 ({ingredient})")
        if shelf_raw is not None and shelf_raw < 0:
            raise PurchaseError(f"{where}: 保质期天数不能为负 ({ingredient})")
        if unit and ingredient in history_units and unit != history_units[ingredient]:
            raise PurchaseError(
                f"{where}: '{ingredient}' 库存单位 '{unit}' 与历史用量单位 "
                f"'{history_units[ingredient]}' 不一致, 请统一单位后重试"
            )
        stock[ingredient] = {
            "current_stock": current, "on_order": on_order or 0.0,
            "pack_size": pack, "shelf_life_days": shelf_raw,
            "min_order": min_order, "unit": unit or history_units.get(ingredient, ""),
        }
    for ingredient in stock:
        if ingredient not in history_units:
            warnings.append(f"库存快照含 '{ingredient}', 但历史用量无此食材, 已跳过该库存行")
    return stock, warnings


def round_up_to_pack(amount: float, pack: float | None, min_order: float | None) -> float:
    if amount <= 0:
        return 0.0
    target = amount
    if min_order is not None:
        target = max(target, min_order)
    if pack:
        return round(math.ceil(target / pack - 1e-9) * pack, 2)
    return round(target, 2)


def build_forecast(history, units, all_dates, stock, target, demand_factor, safety_rate, loss_rate):
    distinct_days = len(all_dates)
    rows = []
    global_warnings = []
    if distinct_days < 7:
        global_warnings.append(f"历史仅覆盖 {distinct_days} 个日期 (<7天), 置信度低, 结果仅供参考并请向用户确认")
    if not (0.5 <= demand_factor <= 2.0):
        global_warnings.append(f"客流调整系数 {demand_factor} 超出常用范围 0.5-2.0, 请确认其依据 (预订/活动/促销预期)")
    for ingredient in sorted(history):
        series = history[ingredient]
        same_weekday = [q for d, q in series if d.weekday() == target.weekday()]
        if len(same_weekday) >= 2:
            baseline = statistics.median(same_weekday[-4:])
            basis = f"same-weekday median n={len(same_weekday[-4:])}"
        else:
            baseline = statistics.median([q for _, q in series])
            basis = f"overall median n={len(series)} (same-weekday n={len(same_weekday)})"
        adjusted = baseline * demand_factor
        info = stock.get(ingredient)
        warnings: list[str] = []
        if info is None:
            warnings.append("无库存记录, 按当前库存0/在途0计算, 请向用户确认")
            current = on_order = 0.0
            pack = min_order = shelf = None
        else:
            current, on_order = info["current_stock"], info["on_order"]
            pack, min_order, shelf = info["pack_size"], info["min_order"], info["shelf_life_days"]
        safety = adjusted * safety_rate
        if shelf is not None and shelf <= 1:
            safety = 0.0
            warnings.append("保质期<=1天, 不设安全库存 (按需采购, 避免次日积压)")
        loss = adjusted * loss_rate
        gross_need = adjusted + safety + loss
        net_before_pack = max(0.0, gross_need - current - on_order)
        purchase = round_up_to_pack(net_before_pack, pack, min_order)
        projected_end = round(current + on_order + purchase - adjusted - loss, 2)
        if distinct_days >= 14 and len(same_weekday) >= 2:
            confidence = "高"
        elif distinct_days >= 7:
            confidence = "中"
        else:
            confidence = "低"
        if len(same_weekday) < 2:
            warnings.append("同星期历史样本不足2个, 基线为总体中位数, 周末/工作日差异可能被抹平")
        if any(d == target for d, _ in series):
            warnings.append("目标日期已出现在历史中, 本次为重算/回测而非未来预测")
        rows.append({
            "ingredient": ingredient,
            "unit": units[ingredient],
            "forecast_quantity": round(adjusted, 2),
            "baseline_quantity": round(baseline, 2),
            "safety_quantity": round(safety, 2),
            "loss_quantity": round(loss, 2),
            "current_stock": round(current, 2),
            "on_order": round(on_order, 2),
            "net_requirement_before_pack": round(net_before_pack, 2),
            "pack_size": pack if pack is not None else "",
            "purchase_quantity": purchase,
            "projected_end_stock": projected_end,
            "basis": basis,
            "confidence": confidence,
            "warnings": "; ".join(warnings),
            "target_date": target.isoformat(),
            "demand_factor": demand_factor,
        })
    return rows, global_warnings


def write_and_verify(output: Path, rows, target, fmt, global_warnings):
    fieldnames = list(rows[0].keys()) if rows else []
    output.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "json":
        payload = {
            "target_date": target.isoformat(),
            "ingredient_count": len(rows),
            "warnings": global_warnings,
            "rows": rows,
        }
        output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        with output.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    # Output validation: re-read and check row count + pack multiples.
    if not output.is_file() or output.stat().st_size == 0:
        raise PurchaseError(f"输出验证失败: 输出文件缺失或为空 {output}")
    written = json.loads(output.read_text(encoding="utf-8"))["rows"] if fmt == "json" else list(
        csv.DictReader(output.open(encoding="utf-8-sig", newline=""))
    )
    if len(written) != len(rows):
        raise PurchaseError(f"输出验证失败: 行数不一致 期望{len(rows)} 实际{len(written)}")
    for row in rows:
        pack = row["pack_size"]
        if pack not in ("", None):
            qty = float(row["purchase_quantity"])
            remainder = qty / float(pack)
            if abs(remainder - round(remainder)) > 0.01:
                raise PurchaseError(f"输出验证失败: {row['ingredient']} 采购量未按包装规格整倍取整")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="预测明日食材采购量 (target-date 默认取历史最大日期+1天)")
    parser.add_argument("--input", required=True, help="历史用量 CSV (date,ingredient,quantity,unit)")
    parser.add_argument("--stock", default=None, help="库存快照 CSV (ingredient,current_stock[,on_order,unit,pack_size,shelf_life_days,min_order])")
    parser.add_argument("--target-date", default=None, help="预测日期 YYYY-MM-DD; 缺省为历史最大日期次日")
    parser.add_argument("--demand-factor", type=float, default=1.0, help="明日客流调整系数 (默认1.0, 须由用户预期给出)")
    parser.add_argument("--safety-rate", type=float, default=0.10, help="安全库存比例=预测量*该值 (默认0.10)")
    parser.add_argument("--loss-rate", type=float, default=0.0, help="预期损耗比例=预测量*该值 (默认0)")
    parser.add_argument("--output", default=None, help="输出路径 (.csv 或 .json); 缺省打印到标准输出")
    parser.add_argument("--format", choices=("csv", "json"), default="csv", help="输出格式 (默认csv)")
    args = parser.parse_args(argv)
    if not (0 < args.demand_factor <= 5):
        parser.error("--demand-factor 必须在 (0, 5] 范围内")
    if not (0 <= args.safety_rate <= 1):
        parser.error("--safety-rate 必须在 [0, 1] 范围内")
    if not (0 <= args.loss_rate <= 1):
        parser.error("--loss-rate 必须在 [0, 1] 范围内")

    try:
        history, units, all_dates = load_history(Path(args.input))
        stock, stock_warnings = load_stock(Path(args.stock) if args.stock else None, units)
        if args.target_date:
            target = parse_date(args.target_date, "--target-date")
        else:
            target = max(all_dates) + timedelta(days=1)
        rows, global_warnings = build_forecast(
            history, units, all_dates, stock, target,
            args.demand_factor, args.safety_rate, args.loss_rate,
        )
        global_warnings = stock_warnings + global_warnings
        if args.output:
            out_path = Path(args.output)
            fmt = "json" if out_path.suffix.lower() == ".json" else args.format
            write_and_verify(out_path, rows, target, fmt, global_warnings)
            print(f"目标日期: {target.isoformat()}  食材数: {len(rows)}  输出: {out_path} (已验证)")
        else:
            writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
            print(f"目标日期: {target.isoformat()}  食材数: {len(rows)}", file=sys.stderr)
        for row in rows:
            print(f"{row['ingredient']}: 预测{row['forecast_quantity']}{row['unit']} "
                  f"建议采购{row['purchase_quantity']}{row['unit']} 置信度{row['confidence']}")
            if row["warnings"]:
                print(f"  警告: {row['warnings']}", file=sys.stderr)
        for warning in global_warnings:
            print(f"警告: {warning}", file=sys.stderr)
        return 0
    except PurchaseError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
