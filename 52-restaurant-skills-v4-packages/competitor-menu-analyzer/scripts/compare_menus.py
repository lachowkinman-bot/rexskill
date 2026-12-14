#!/usr/bin/env python3
"""Compare two restaurant menus deterministically.

Reads an own menu and a competitor menu (csv / json / xlsx), then writes:
  - category_comparison.csv : per-category item counts and shares
  - price_overlap.csv       : listed-price difference for exact-name overlaps
  - comparison.json         : full detail (counts, overlaps, price stats)
  - summary.md              : short human-readable digest

Exit codes: 0 = success, 2 = input/usage error, 1 = output/runtime error.
Only the standard library is required; .xlsx input needs openpyxl.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

NAME_ALIASES = ["菜品名称", "菜品名", "名称", "name", "dish_name", "item_name", "item"]
CATEGORY_ALIASES = ["分类", "类别", "category", "cat"]
PRICE_ALIASES = ["标价", "价格", "price", "unit_price"]
OPTIONAL_ALIASES = {
    "规格": ["规格", "份量", "spec", "size"],
    "描述": ["描述", "description", "说明"],
    "招牌标识": ["招牌标识", "招牌", "signature", "is_signature"],
}
REQUIRED = {"菜品名称": NAME_ALIASES, "分类": CATEGORY_ALIASES, "标价": PRICE_ALIASES}
PUNCT_RE = re.compile(r"[\s·\-—–_()（）【】\[\]\"'’‘，。、：:；;]")


class InputError(Exception):
    pass


def normalize_name(raw: str) -> str:
    return PUNCT_RE.sub("", str(raw).strip()).lower()


def parse_price(raw):
    if raw is None:
        return None
    text = str(raw).strip().replace("¥", "").replace("￥", "").replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def pick_column(headers, aliases):
    lower = {str(h).strip().lower(): h for h in headers}
    for alias in aliases:
        if alias.lower() in lower:
            return lower[alias.lower()]
    return None


def read_rows(path: Path):
    if not path.is_file():
        raise InputError(f"菜单文件不存在: {path}")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            return list(csv.DictReader(fh))
    if suffix == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as exc:
            raise InputError(f"{path.name} 不是有效 JSON: {exc}") from exc
        if not isinstance(data, list) or not data or not all(isinstance(r, dict) for r in data):
            raise InputError(f"{path.name} 应为非空对象数组（每行一个菜品对象）")
        return data
    if suffix in (".xlsx", ".xlsm"):
        try:
            import openpyxl  # noqa: PLC0415
        except ImportError as exc:
            raise InputError("读取 .xlsx 需要 openpyxl，请安装后重试，或另存为 .csv") from exc
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            ws = wb.active
            rows = list(ws.iter_rows(values_only=True))
        finally:
            wb.close()
        if not rows:
            raise InputError(f"{path.name} 工作表为空")
        headers = ["" if c is None else str(c) for c in rows[0]]
        return [dict(zip(headers, r)) for r in rows[1:] if any(c is not None for c in r)]
    raise InputError(f"不支持的文件类型 {suffix or '(无扩展名)'}: {path.name}，请提供 .csv / .json / .xlsx")


def normalize_menu(rows, label):
    if not rows:
        raise InputError(f"{label}菜单为空，没有可对比的菜品行")
    headers = list(rows[0].keys())
    col = {}
    missing = []
    for canonical, aliases in REQUIRED.items():
        found = pick_column(headers, aliases)
        if found is None:
            missing.append(canonical)
        col[canonical] = found
    if missing:
        raise InputError(
            f"{label}菜单缺少必需列 {missing}；实际列为 {headers}。"
            "必需列：菜品名称、分类、标价（可用别名见脚本说明），请补齐后重试，不要猜测列含义。"
        )
    opt_col = {}
    for canonical, aliases in OPTIONAL_ALIASES.items():
        opt_col[canonical] = pick_column(headers, aliases)

    items, unpriced, blank_name = [], 0, 0
    for idx, row in enumerate(rows, start=2):
        name = str(row.get(col["菜品名称"]) or "").strip()
        if not name:
            blank_name += 1
            continue
        category = str(row.get(col["分类"]) or "").strip() or "未分类"
        value = parse_price(row.get(col["标价"]))
        if value is None:
            unpriced += 1
        item = {
            "row": idx,
            "菜品名称": name,
            "normalized": normalize_name(name),
            "分类": category,
            "标价": value,
        }
        for canonical, found in opt_col.items():
            item[canonical] = str(row.get(found) or "").strip() if found else ""
        items.append(item)
    if not items:
        raise InputError(f"{label}菜单没有可用的菜品行（菜品名称全为空）")
    warnings = []
    if unpriced:
        warnings.append(f"{label}有 {unpriced} 行标价为空或不可解析，未计入价位统计")
    if blank_name:
        warnings.append(f"{label}有 {blank_name} 行菜品名称为空，已跳过")
    dup = [n for n, c in Counter(i["normalized"] for i in items).items() if c > 1]
    if dup:
        warnings.append(f"{label}存在同名重复行（归一化后）: {dup}；同名标价差以首次出现为准")
    return items, warnings


def price_stats(items):
    values = [i["标价"] for i in items if i["标价"] is not None]
    if not values:
        return {"priced_count": 0}
    return {
        "priced_count": len(values),
        "min": round(min(values), 2),
        "median": round(statistics.median(values), 2),
        "mean": round(statistics.mean(values), 2),
        "max": round(max(values), 2),
    }


def compare(own_items, comp_items):
    own_cat = Counter(i["分类"] for i in own_items)
    comp_cat = Counter(i["分类"] for i in comp_items)
    categories = []
    for cat in sorted(set(own_cat) | set(comp_cat)):
        own_n, comp_n = own_cat.get(cat, 0), comp_cat.get(cat, 0)
        own_share = round(own_n / len(own_items) * 100, 2)
        comp_share = round(comp_n / len(comp_items) * 100, 2)
        categories.append({
            "分类": cat,
            "本店菜品数": own_n,
            "对手菜品数": comp_n,
            "本店占比%": own_share,
            "对手占比%": comp_share,
            "占比差(对手-本店,百分点)": round(comp_share - own_share, 2),
        })

    def by_norm(items):
        out = {}
        for i in items:
            out.setdefault(i["normalized"], i)
        return out

    own_by, comp_by = by_norm(own_items), by_norm(comp_items)
    overlap_norm = sorted(set(own_by) & set(comp_by))
    overlaps = []
    for norm in overlap_norm:
        o, c = own_by[norm], comp_by[norm]
        row = {
            "菜品名称": o["菜品名称"],
            "本店分类": o["分类"],
            "对手分类": c["分类"],
            "本店标价": o["标价"],
            "对手标价": c["标价"],
            "本店规格": o.get("规格", ""),
            "对手规格": c.get("规格", ""),
        }
        if o["标价"] is not None and c["标价"] is not None and o["标价"] != 0:
            row["标价差额(对手-本店)"] = round(c["标价"] - o["标价"], 2)
            row["标价差额率%"] = round((c["标价"] - o["标价"]) / o["标价"] * 100, 2)
        overlaps.append(row)

    union = set(own_by) | set(comp_by)
    return {
        "own": {"item_count": len(own_items), "price_stats": price_stats(own_items)},
        "competitor": {"item_count": len(comp_items), "price_stats": price_stats(comp_items)},
        "categories": categories,
        "only_in_own_categories": sorted(set(own_cat) - set(comp_cat)),
        "only_in_competitor_categories": sorted(set(comp_cat) - set(own_cat)),
        "overlap": overlaps,
        "overlap_count": len(overlaps),
        "overlap_rate_jaccard%": round(len(overlaps) / len(union) * 100, 2) if union else 0.0,
        "only_in_own_dishes": sorted(i["菜品名称"] for k, i in own_by.items() if k not in comp_by),
        "only_in_competitor_dishes": sorted(i["菜品名称"] for k, i in comp_by.items() if k not in own_by),
    }


def write_outputs(result, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    cat_path = out_dir / "category_comparison.csv"
    with cat_path.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(result["categories"][0].keys()) if result["categories"] else
                           ["分类", "本店菜品数", "对手菜品数"])
        w.writeheader()
        w.writerows(result["categories"])

    ov_path = out_dir / "price_overlap.csv"
    ov_fields = ["菜品名称", "本店分类", "对手分类", "本店标价", "对手标价",
                 "标价差额(对手-本店)", "标价差额率%", "本店规格", "对手规格"]
    with ov_path.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=ov_fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(result["overlap"])

    json_path = out_dir / "comparison.json"
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# 菜单结构对比摘要（脚本生成）",
        "",
        f"- 本店菜品数: {result['own']['item_count']}，对手菜品数: {result['competitor']['item_count']}",
        f"- 同名重合菜品: {result['overlap_count']} 个（重合率 {result['overlap_rate_jaccard%']}%）",
        f"- 对手独有分类: {', '.join(result['only_in_competitor_categories']) or '无'}",
        f"- 本店独有分类: {', '.join(result['only_in_own_categories']) or '无'}",
        "",
        "## 同名菜品标价差（原始差额；规格不同时不可直接下贵贱结论）",
    ]
    for o in result["overlap"]:
        diff = o.get("标价差额(对手-本店)")
        lines.append(
            f"- {o['菜品名称']}: 本店 {o['本店标价']} / 对手 {o['对手标价']}"
            + (f"，差额 {diff:+}" if diff is not None else "，标价不完整")
            + f"（规格 本店={o['本店规格'] or '未注'}，对手={o['对手规格'] or '未注'}）"
        )
    if not result["overlap"]:
        lines.append("- 无精确同名菜品；近似菜名需人工列为待确认，不要自动合并")
    md_path = out_dir / "summary.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    for p in (cat_path, ov_path, json_path, md_path):
        if not p.is_file() or p.stat().st_size == 0:
            raise RuntimeError(f"输出验证失败，文件缺失或为空: {p}")
    return [cat_path, ov_path, json_path, md_path]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="对比本店与竞争对手菜单结构，输出分类对比与同名标价差")
    ap.add_argument("--own", required=True, help="本店菜单文件路径（.csv/.json/.xlsx）")
    ap.add_argument("--competitor", required=True, help="对手菜单文件路径（.csv/.json/.xlsx）")
    ap.add_argument("--output-dir", required=True, help="输出目录（不存在时自动创建）")
    args = ap.parse_args(argv)
    try:
        own_items, own_warn = normalize_menu(read_rows(Path(args.own)), "本店")
        comp_items, comp_warn = normalize_menu(read_rows(Path(args.competitor)), "对手")
        result = compare(own_items, comp_items)
        result["warnings"] = own_warn + comp_warn
        outputs = write_outputs(result, Path(args.output_dir))
    except InputError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"错误: 文件读写失败: {exc}", file=sys.stderr)
        return 1
    except RuntimeError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1
    for w in result["warnings"]:
        print(f"警告: {w}", file=sys.stderr)
    print(f"对比完成: 本店 {result['own']['item_count']} 个菜品，对手 {result['competitor']['item_count']} 个菜品，"
          f"同名重合 {result['overlap_count']} 个")
    for p in outputs:
        print(f"已生成: {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
