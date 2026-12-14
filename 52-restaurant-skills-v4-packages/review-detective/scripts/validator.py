#!/usr/bin/env python3
"""Validate a restaurant bad-review file before analysis.

Stdlib-only (no pandas/numpy). Reads .csv/.json review exports, checks
required fields, completeness, rating range, duplicates and possible
personal data in review text.

Usage:
    python scripts/validator.py --input examples/sample_bad_reviews.csv
    python scripts/validator.py --input reviews.csv --min-rows 30

Exit codes: 0 = passed (warnings allowed), 1 = validation failed,
2 = input missing/unreadable or unsupported format.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from config import COMPLETENESS_THRESHOLD, FIELD_ALIASES
except Exception:  # pragma: no cover - fallback if run outside scripts/
    COMPLETENESS_THRESHOLD = 95.0
    FIELD_ALIASES = {
        "date": ["date", "日期"],
        "platform": ["platform", "平台"],
        "rating": ["rating", "评分", "星级"],
        "review_text": ["review_text", "review", "content", "评价内容", "评论"],
    }

PHONE_RE = re.compile(r"1[3-9]\d{9}")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
LONG_NUMBER_RE = re.compile(r"\d{12,}")


def normalize_columns(columns):
    """Map canonical field names to the column names present in the file."""
    mapping = {}
    lower = {str(c).strip().lower(): c for c in columns}
    for canonical, aliases in FIELD_ALIASES.items():
        for alias in aliases:
            if alias.lower() in lower:
                mapping[canonical] = lower[alias.lower()]
                break
    return mapping


def load_rows(path: Path):
    """Return (rows, columns). Supports .csv and .json exports."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                raise ValueError("CSV文件无表头")
            rows = [dict(r) for r in reader]
            return rows, list(reader.fieldnames)
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict):
            data = data.get("reviews") or data.get("data") or []
        if not isinstance(data, list):
            raise ValueError("JSON应为列表或含 reviews/data 列表的对象")
        columns = list(data[0].keys()) if data and isinstance(data[0], dict) else []
        return [dict(r) for r in data], columns
    raise ValueError(f"不支持的格式: {suffix or '(无扩展名)'}，请使用 .csv/.json（.xlsx请先另存为.csv）")


def validate_rows(rows, columns, min_rows=1, required=("review_text",)):
    """Validate normalized rows/columns; returns a JSON-serializable dict."""
    issues = []
    mapping = normalize_columns(columns)

    for field in required:
        if field not in mapping:
            issues.append({
                "level": "error",
                "field": field,
                "message": f"缺少必需字段: {field}",
                "suggestion": "review_text/评价内容列不能为空；样例见 examples/sample_bad_reviews.csv",
            })

    total = len(rows)
    if total < min_rows:
        issues.append({
            "level": "error" if total == 0 else "warning",
            "field": "row_count",
            "message": f"样本量 {total} 小于最低要求 {min_rows}",
            "suggestion": "样本太小不能算占比结论；至少补到能支撑判断的数量，或在报告中明确标注小样本局限",
        })

    text_col = mapping.get("review_text")
    rating_col = mapping.get("rating")
    completeness = {}
    if total:
        for canonical, col in mapping.items():
            non_empty = sum(1 for r in rows if str(r.get(col, "")).strip() != "")
            completeness[canonical] = round(non_empty / total * 100, 2)
            if canonical in required and completeness[canonical] < COMPLETENESS_THRESHOLD:
                issues.append({
                    "level": "error",
                    "field": canonical,
                    "message": f"字段 {canonical} 完整性 {completeness[canonical]}% 低于阈值 {COMPLETENESS_THRESHOLD}%",
                    "suggestion": "补齐空评价文本或剔除空行后重传",
                })

    bad_rating = 0
    if rating_col and total:
        for r in rows:
            raw = str(r.get(rating_col, "")).strip()
            if raw == "":
                continue
            try:
                value = float(raw)
            except ValueError:
                bad_rating += 1
                continue
            if not 1 <= value <= 5:
                bad_rating += 1
    if bad_rating:
        issues.append({
            "level": "warning",
            "field": "rating",
            "message": f"{bad_rating} 条评分不在 1-5 或非数值",
            "suggestion": "核对评分口径（星级/分数制）；无法确认时不要按星级过滤负面评论",
        })

    duplicate_texts = 0
    if text_col and total:
        texts = [str(r.get(text_col, "")).strip() for r in rows if str(r.get(text_col, "")).strip()]
        duplicate_texts = sum(c - 1 for c in Counter(texts).values() if c > 1)
    if duplicate_texts:
        issues.append({
            "level": "warning",
            "field": "review_text",
            "message": f"发现 {duplicate_texts} 条重复文本（疑似重复导出/刷评）",
            "suggestion": "主题计数前先去重；刷评嫌疑要单独标注，不得直接当真实顾客声音",
        })

    pii_hits = 0
    if text_col:
        for r in rows:
            text = str(r.get(text_col, ""))
            if PHONE_RE.search(text) or EMAIL_RE.search(text) or LONG_NUMBER_RE.search(text):
                pii_hits += 1
    if pii_hits:
        issues.append({
            "level": "warning",
            "field": "review_text",
            "message": f"{pii_hits} 条评价疑似含手机号/邮箱/长编号等个人信息",
            "suggestion": "输出前必须脱敏（executor.py 已自动替换手机号/邮箱/长编号），不得原样转发",
        })

    if "rating" not in mapping:
        issues.append({
            "level": "warning",
            "field": "rating",
            "message": "无评分列，无法确认负面口径",
            "suggestion": "只能把输入整体当候选差评并在报告中声明口径，或向用户补要星级列",
        })

    errors = sum(1 for i in issues if i["level"] == "error")
    return {
        "passed": errors == 0,
        "row_count": total,
        "columns": list(columns),
        "mapped_fields": mapping,
        "completeness": completeness,
        "errors": errors,
        "warnings": len(issues) - errors,
        "issues": issues,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Validate a bad-review CSV/JSON file before analysis.")
    parser.add_argument("--input", required=True, help="Input file, e.g. examples/sample_bad_reviews.csv (forward slashes)")
    parser.add_argument("--min-rows", type=int, default=1, help="Minimum rows expected (default: 1; use 30 for share-level conclusions)")
    args = parser.parse_args(argv)

    path = Path(args.input)
    if not path.is_file():
        print(json.dumps({"passed": False, "error": f"文件不存在: {args.input}"}, ensure_ascii=False, indent=2))
        return 2
    try:
        rows, columns = load_rows(path)
    except Exception as exc:  # unreadable input is a usage error, not a data verdict
        print(json.dumps({"passed": False, "error": f"无法读取输入: {exc}"}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2

    result = validate_rows(rows, columns, min_rows=max(1, args.min_rows))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
