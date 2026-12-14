#!/usr/bin/env python3
"""比较自有价与竞品价，生成逐项价格差与跟随毛利汇总。

仅依赖标准库。必需列：competitor, item, own_price, competitor_price。
可选列：own_cost, own_volume, competitor_volume。
退出码：0 = 成功生成输出；2 = 输入缺失、字段缺失或数值非法。
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

REQUIRED_COLUMNS = ["competitor", "item", "own_price", "competitor_price"]
OPTIONAL_NUMERIC = ["own_cost", "own_volume", "competitor_volume"]


def fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 2


def parse_float(value, field: str, row_no: int):
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"第 {row_no} 行字段 {field} 不是数值: {value!r}") from None


def load_rows(path: Path):
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise ValueError("CSV 缺少表头行")
            return list(reader), [name.strip() for name in reader.fieldnames if name]
    if suffix == ".json":
        with path.open(encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, list) or not data or not all(isinstance(r, dict) for r in data):
            raise ValueError("JSON 输入须是非空对象数组")
        columns = sorted({key for row in data for key in row})
        return data, columns
    raise ValueError(f"不支持的输入格式: {path.suffix or '(无扩展名)'}，仅支持 .csv / .json")


def analyze(rows):
    items = []
    for index, row in enumerate(rows, start=2):
        competitor = str(row.get("competitor", "")).strip()
        item = str(row.get("item", "")).strip()
        if not competitor or not item:
            raise ValueError(f"第 {index} 行 competitor / item 为空")
        own_price = parse_float(row.get("own_price"), "own_price", index)
        competitor_price = parse_float(row.get("competitor_price"), "competitor_price", index)
        if own_price <= 0:
            raise ValueError(f"第 {index} 行 own_price 必须大于 0")
        if competitor_price < 0:
            raise ValueError(f"第 {index} 行 competitor_price 不能为负")

        entry = {
            "competitor": competitor,
            "item": item,
            "own_price": own_price,
            "competitor_price": competitor_price,
            "gap": round(competitor_price - own_price, 2),
            "gap_pct_vs_own": round((competitor_price - own_price) / own_price * 100, 2),
            "status": "竞品更低" if competitor_price < own_price else ("持平" if competitor_price == own_price else "竞品更高"),
        }
        for field in OPTIONAL_NUMERIC:
            raw = row.get(field)
            if raw is not None and str(raw).strip() != "":
                entry[field] = parse_float(raw, field, index)
        if "own_cost" in entry:
            matched_margin = competitor_price - entry["own_cost"]
            entry["matched_margin"] = round(matched_margin, 2)
            entry["matched_margin_rate_pct"] = (
                round(matched_margin / competitor_price * 100, 2) if competitor_price > 0 else None
            )
        items.append(entry)

    by_competitor = {}
    for entry in items:
        bucket = by_competitor.setdefault(
            entry["competitor"],
            {"items": 0, "竞品更低": 0, "持平": 0, "竞品更高": 0, "gap_pct_sum": 0.0},
        )
        bucket["items"] += 1
        bucket[entry["status"]] += 1
        bucket["gap_pct_sum"] += entry["gap_pct_vs_own"]
    for bucket in by_competitor.values():
        bucket["avg_gap_pct_vs_own"] = round(bucket.pop("gap_pct_sum") / bucket["items"], 2)

    return {
        "required_columns": REQUIRED_COLUMNS,
        "total_items": len(items),
        "items": items,
        "by_competitor": by_competitor,
    }


def render_markdown(result) -> str:
    lines = [
        "# 竞品价格对比与应对测算",
        "",
        f"- 可比项总数：{result['total_items']}",
        "",
        "| 竞品 | 可比项 | 自有价 | 竞品价 | 价格差 | 价格差率% | 状态 | 跟随后的单位毛利 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for entry in result["items"]:
        margin = entry.get("matched_margin", "未提供成本，未测算")
        lines.append(
            f"| {entry['competitor']} | {entry['item']} | {entry['own_price']:.2f} | "
            f"{entry['competitor_price']:.2f} | {entry['gap']:.2f} | {entry['gap_pct_vs_own']:.2f} | "
            f"{entry['status']} | {margin} |"
        )
    lines += ["", "## 按竞品汇总", ""]
    for name, bucket in sorted(result["by_competitor"].items()):
        lines.append(
            f"- {name}：共 {bucket['items']} 项，竞品更低 {bucket['竞品更低']} 项、持平 {bucket['持平']} 项、"
            f"竞品更高 {bucket['竞品更高']} 项，平均价格差率 {bucket['avg_gap_pct_vs_own']}%（相对自有价）。"
        )
    lines.append("")
    lines.append("注：价格差为竞品价减自有价；跟随毛利仅在提供了自有单位成本时计算。")
    return "\n".join(lines) + "\n"


def write_output(path_text: str, content: str, label: str) -> bool:
    target = Path(path_text)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    except OSError as exc:
        print(f"error: 无法写入{label} {target}: {exc}", file=sys.stderr)
        return False
    if not target.is_file() or target.stat().st_size == 0:
        print(f"error: 输出校验失败，{label}为空或未生成: {target}", file=sys.stderr)
        return False
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="比较自有价与竞品价，测算价格差与跟随毛利。")
    parser.add_argument("--input", required=True, help="输入 CSV 或 JSON 文件路径（相对或绝对均可，由调用方提供）")
    parser.add_argument("--output-json", default="", help="输出 JSON 汇总路径；省略时不写文件")
    parser.add_argument("--output-md", default="", help="输出 Markdown 报告路径；省略时不写文件")
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    if not input_path.is_file():
        return fail(f"输入文件不存在: {input_path}；请先让用户提供竞品对比文件，或把粘贴的表格另存为 CSV 后再运行")

    try:
        rows, columns = load_rows(input_path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return fail(str(exc))

    if not rows:
        return fail("输入数据为空，没有可比项")

    missing = [col for col in REQUIRED_COLUMNS if col not in columns]
    if missing:
        return fail(f"缺少必需字段: {', '.join(missing)}；必需字段为 {', '.join(REQUIRED_COLUMNS)}，可选字段为 {', '.join(OPTIONAL_NUMERIC)}")

    try:
        result = analyze(rows)
    except ValueError as exc:
        return fail(str(exc))

    if args.output_json and not write_output(args.output_json, json.dumps(result, ensure_ascii=False, indent=2) + "\n", "JSON"):
        return 2
    if args.output_md and not write_output(args.output_md, render_markdown(result), "Markdown"):
        return 2
    if not args.output_json and not args.output_md:
        print(json.dumps(result, ensure_ascii=False, indent=2))

    print(f"ok: 已分析 {result['total_items']} 个可比项，涉及 {len(result['by_competitor'])} 个竞品")
    return 0


if __name__ == "__main__":
    sys.exit(main())
