#!/usr/bin/env python3
"""Analyze restaurant negative reviews: keyword/theme counts + evidence.

Core counting is stdlib-only (.csv/.json input, JSON summary out).
.xlsx output needs openpyxl and .docx output needs python-docx; if a
requested optional library is missing the script exits with code 2 and
says what to install instead of writing a placeholder file.

Usage:
    python scripts/executor.py --input examples/sample_bad_reviews.csv --output-dir out
    python scripts/executor.py --input reviews.csv --formats xlsx,docx,json --output-dir out

Exit codes: 0 = done, 1 = no usable negative reviews / empty input,
2 = missing file, unsupported format, or missing optional dependency.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from config import FIELD_ALIASES, MIN_REVIEWS_FOR_SHARE, NEGATIVE_MAX_RATING, THEMES, THEME_ACTIONS
except Exception:  # pragma: no cover - fallback if run outside scripts/
    NEGATIVE_MAX_RATING = 2
    MIN_REVIEWS_FOR_SHARE = 30
    FIELD_ALIASES = {"date": ["date", "日期"], "platform": ["platform", "平台"],
                     "rating": ["rating", "评分", "星级"], "review_text": ["review_text", "评价内容", "评论"]}
    THEMES = {"等待慢/出餐慢": ["太慢了", "出餐慢"], "服务态度": ["态度差", "服务态度"]}
    THEME_ACTIONS = {}

PHONE_RE = re.compile(r"1[3-9]\d{9}")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
LONG_NUMBER_RE = re.compile(r"\d{12,}")


def redact(text: str) -> str:
    """Remove likely personal data before any evidence quote is written out."""
    text = PHONE_RE.sub("[手机号已脱敏]", text)
    text = EMAIL_RE.sub("[邮箱已脱敏]", text)
    text = LONG_NUMBER_RE.sub("[长编号已脱敏]", text)
    return text


def _map_columns(columns):
    lower = {str(c).strip().lower(): c for c in columns}
    mapping = {}
    for canonical, aliases in FIELD_ALIASES.items():
        for alias in aliases:
            if alias.lower() in lower:
                mapping[canonical] = lower[alias.lower()]
                break
    return mapping


def load_rows(path: Path):
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                raise ValueError("CSV文件无表头")
            return [dict(r) for r in reader], list(reader.fieldnames)
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict):
            data = data.get("reviews") or data.get("data") or []
        if not isinstance(data, list):
            raise ValueError("JSON应为列表或含 reviews/data 列表的对象")
        columns = list(data[0].keys()) if data and isinstance(data[0], dict) else []
        return [dict(r) for r in data], columns
    if suffix == ".txt":
        lines = [ln.strip() for ln in path.read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
        return [{"review_text": ln} for ln in lines], ["review_text"]
    raise ValueError(f"不支持的格式: {suffix or '(无扩展名)'}，请用 .csv/.json/.txt（.xlsx请先另存为.csv）")


def normalize(rows, columns):
    """Return (negative_reviews, meta). Reviews carry redacted text only."""
    mapping = _map_columns(columns)
    if "review_text" not in mapping:
        raise ValueError(f"缺少评价文本列（accepted: {FIELD_ALIASES['review_text']}），实际列: {columns}")

    reviews, skipped_empty = [], 0
    for raw in rows:
        text = str(raw.get(mapping["review_text"], "") or "").strip()
        if not text:
            skipped_empty += 1
            continue
        rating = None
        if "rating" in mapping:
            try:
                rating = float(str(raw.get(mapping["rating"], "")).strip())
            except ValueError:
                rating = None
        reviews.append({
            "date": str(raw.get(mapping.get("date", ""), "") or "").strip(),
            "platform": str(raw.get(mapping.get("platform", ""), "") or "").strip() or "未知",
            "rating": rating,
            "text": redact(text),
        })

    has_rating = any(r["rating"] is not None for r in reviews)
    if has_rating:
        negative = [r for r in reviews if r["rating"] is None or r["rating"] <= NEGATIVE_MAX_RATING]
        kept_unrated = sum(1 for r in reviews if r["rating"] is None)
    else:
        # No rating column: treat the whole input as candidate bad reviews
        # but say so in meta instead of silently calling it verified negatives.
        negative, kept_unrated = reviews, 0

    # De-duplicate identical texts so a double export cannot inflate a theme.
    seen, unique = set(), []
    for r in negative:
        if r["text"] in seen:
            continue
        seen.add(r["text"])
        unique.append(r)

    meta = {
        "total_rows": len(rows),
        "skipped_empty_text": skipped_empty,
        "has_rating_column": has_rating,
        "unrated_kept": kept_unrated,
        "duplicates_removed": len(negative) - len(unique),
        "negative_count": len(unique),
        "small_sample": len(unique) < MIN_REVIEWS_FOR_SHARE,
        "negative_definition": (
            f"rating <= {NEGATIVE_MAX_RATING:g}（无评分行保留并单列）" if has_rating
            else "无评分列，输入整体按候选差评处理（口径未验证）"
        ),
    }
    return unique, meta


def analyze(reviews):
    """Count themes/keywords per review (once per theme) with evidence."""
    theme_rows, keyword_counts, evidence = [], Counter(), defaultdict(list)
    platform_counts, date_counts = Counter(), Counter()
    unmatched = 0

    for review in reviews:
        hit_any = False
        review_keywords = set()
        for theme, keywords in THEMES.items():
            hits = [kw for kw in keywords if kw in review["text"]]
            if hits:
                hit_any = True
                theme_rows.append({"theme": theme, "text": review["text"]})
                review_keywords.update(hits)
                if len(evidence[theme]) < 3:
                    evidence[theme].append(review["text"][:120])
        # One count per keyword per review, even if a keyword sits in two themes.
        keyword_counts.update(review_keywords)
        if not hit_any:
            unmatched += 1
        platform_counts[review["platform"]] += 1
        if review["date"]:
            date_counts[review["date"]] += 1

    per_theme = Counter(row["theme"] for row in theme_rows)
    total = len(reviews) or 1
    themes = [{
        "theme": theme,
        "review_count": count,
        "share_of_negative": round(count / total * 100, 1),
        "top_keywords": [kw for kw, _ in keyword_counts.most_common() if kw in THEMES[theme]][:5],
        "evidence": evidence.get(theme, []),
        "first_action": THEME_ACTIONS.get(theme, ""),
    } for theme, count in per_theme.most_common()]

    return {
        "themes": themes,
        "unmatched_count": unmatched,
        "keywords": [{"keyword": kw, "count": c} for kw, c in keyword_counts.most_common()],
        "by_platform": dict(platform_counts.most_common()),
        "by_date": dict(sorted(date_counts.items())),
    }


def write_xlsx(summary, reviews, output_path: Path):
    try:
        from openpyxl import Workbook
    except ImportError as exc:
        raise RuntimeError("缺少 openpyxl，无法生成 .xlsx；请先安装 openpyxl，或改用 --formats json") from exc
    wb = Workbook()
    ws = wb.active
    ws.title = "概览"
    ws.append(["指标", "值"])
    for key, value in summary["meta"].items():
        ws.append([key, value])
    ws.append(["未命中主题关键词的差评数", summary["analysis"]["unmatched_count"]])

    ws = wb.create_sheet("主题统计")
    ws.append(["主题", "命中差评数", "占差评总数%", "高频关键词", "首要行动（待5Why确认）", "证据摘录（已脱敏）"])
    for t in summary["analysis"]["themes"]:
        ws.append([t["theme"], t["review_count"], t["share_of_negative"],
                   "、".join(t["top_keywords"]), t["first_action"], " | ".join(t["evidence"])])

    ws = wb.create_sheet("关键词")
    ws.append(["关键词", "命中评论数（同一评论同一关键词只计一次）"])
    for row in summary["analysis"]["keywords"]:
        ws.append([row["keyword"], row["count"]])

    ws = wb.create_sheet("证据摘录")
    ws.append(["日期", "平台", "评分", "评价内容（已脱敏）"])
    for r in reviews:
        ws.append([r["date"], r["platform"], r["rating"], r["text"]])

    ws = wb.create_sheet("改进清单")
    ws.append(["主题", "行动项（先5Why确认根因）", "责任人", "截止日", "状态", "验收标准"])
    for t in summary["analysis"]["themes"]:
        ws.append([t["theme"], t["first_action"], "", "", "待办", "复盘时该主题差评数/占比下降且无新证据反例"])
    wb.save(output_path)
    return str(output_path)


def write_docx(summary, output_path: Path):
    try:
        import docx
    except ImportError as exc:
        raise RuntimeError("缺少 python-docx，无法生成 .docx；请先安装 python-docx，或改用 --formats json") from exc
    document = docx.Document()
    document.add_heading("昨日差评关键词分析报告", level=1)
    meta, analysis = summary["meta"], summary["analysis"]
    document.add_paragraph(f"负面口径：{meta['negative_definition']}；样本量 N={meta['negative_count']}。"
                           + ("样本量偏小，占比仅供线索、不可直接下结论。" if meta["small_sample"] else ""))
    document.add_heading("核心发现", level=2)
    for t in analysis["themes"][:5]:
        document.add_paragraph(f"{t['theme']}：{t['review_count']} 条（{t['share_of_negative']}%），"
                               f"关键词 {'、'.join(t['top_keywords'])}。")
    document.add_heading("主题证据与首要行动", level=2)
    for t in analysis["themes"]:
        document.add_heading(t["theme"], level=3)
        for quote in t["evidence"]:
            document.add_paragraph(f"证据（已脱敏）：{quote}", style="List Bullet")
        document.add_paragraph(f"首要行动（待 5Why 确认根因）：{t['first_action']}")
    document.add_heading("局限与下一步", level=2)
    document.add_paragraph(f"未命中现有关键词的差评 {analysis['unmatched_count']} 条需人工通读后再归类；"
                           "关键词高频不等于根因，须结合排班、出餐、留样等门店记录做 5Why。")
    document.save(str(output_path))
    return str(output_path)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Analyze negative reviews into themes/keywords with redacted evidence.")
    parser.add_argument("--input", required=True, help="Review file (.csv/.json/.txt), e.g. examples/sample_bad_reviews.csv")
    parser.add_argument("--output-dir", default="out", help="Output directory (default: out)")
    parser.add_argument("--formats", default="json,xlsx,docx", help="Comma list: json,xlsx,docx (default: json,xlsx,docx)")
    args = parser.parse_args(argv)

    path = Path(args.input)
    if not path.is_file():
        print(f"error: 文件不存在: {args.input}", file=sys.stderr)
        return 2
    try:
        rows, columns = load_rows(path)
        reviews, meta = normalize(rows, columns)
    except Exception as exc:
        print(f"error: 无法读取/识别输入: {exc}", file=sys.stderr)
        return 2

    if not reviews:
        print(json.dumps({"meta": meta, "error": "无可用负面评论（空文本已跳过，请检查输入）"}, ensure_ascii=False, indent=2))
        return 1

    summary = {"meta": meta, "analysis": analyze(reviews)}
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    formats = [f.strip().lower() for f in args.formats.split(",") if f.strip()]
    outputs = []
    try:
        if "json" in formats:
            json_path = out_dir / "review_analysis.json"
            json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
            outputs.append(str(json_path))
        if "xlsx" in formats:
            outputs.append(write_xlsx(summary, reviews, out_dir / "review_analysis.xlsx"))
        if "docx" in formats:
            outputs.append(write_docx(summary, out_dir / "review_analysis.docx"))
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(json.dumps({"meta": meta, "themes": summary["analysis"]["themes"],
                      "unmatched_count": summary["analysis"]["unmatched_count"],
                      "outputs": outputs}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
