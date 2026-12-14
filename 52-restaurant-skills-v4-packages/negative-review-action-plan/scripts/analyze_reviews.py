#!/usr/bin/env python3
"""Summarize negative restaurant reviews from a CSV export.

Reads a user-provided CSV of reviews, classifies each negative review by
primary theme using deterministic keyword rules, aggregates by store and
theme, and writes an evidence table (CSV) plus an optional JSON summary.
Columns for root cause, action, owner, deadline and verification are left
blank for the user/team to fill in -- this script never invents them.

Exit codes: 0 = output written and re-read successfully;
2 = usage/input problem (missing file/column, wrong suffix, empty input);
1 = processing/output problem.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

REQUIRED = ["date", "store", "rating", "review_text"]
OPTIONAL = ["platform"]
HEADER_ALIASES = {
    "date": "date", "日期": "date", "评价日期": "date",
    "store": "store", "门店": "store", "门店名称": "store",
    "rating": "rating", "评分": "rating", "星级": "rating", "评价星级": "rating",
    "review_text": "review_text", "评价内容": "review_text",
    "评论内容": "review_text", "原文": "review_text", "评价原文": "review_text",
    "platform": "platform", "平台": "platform",
}

# Priority order matters: the first matching theme is the primary theme.
THEME_KEYWORDS = [
    ("食品安全与健康", "P0", ["异物", "过敏", "腹泻", "拉肚子", "变质", "吃坏", "虫子", "食物中毒"]),
    ("出品错误与漏单", "", ["上错菜", "错单", "漏单", "漏上", "少了一份", "记错", "做错了"]),
    ("配送与包装", "", ["外卖", "包装破", "洒了", "配送慢", "汤洒", "餐盒破"]),
    ("环境卫生", "", ["卫生差", "很脏", "桌子黏", "地上很油", "厕所脏", "蟑螂", "不干净", "黏糊糊"]),
    ("上菜与等待", "", ["等位", "等了很久", "上菜慢", "出餐慢", "排队", "久等", "等太久", "半小时才"]),
    ("服务态度与沟通", "", ["态度差", "服务差", "脸色难看", "爱答不理", "不理人", "凶巴巴", "没人过来", "催了两次"]),
    ("性价比感知", "", ["性价比低", "不值", "太贵", "分量太少", "量太少"]),
    ("菜品口味与品质", "", ["太咸", "太淡", "没味", "难吃", "口味", "糊了", "不新鲜", "没法吃"]),
]
NEGATIVE_TEXT_HINTS = ["难吃", "差", "慢", "脏", "错", "漏", "态度", "异物", "不舒服", "太贵", "没法吃"]
PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
LONG_DIGITS_RE = re.compile(r"(?<!\d)\d{12,}(?!\d)")


def redact(text: str) -> str:
    text = PHONE_RE.sub("[电话脱敏]", text)
    text = EMAIL_RE.sub("[邮箱脱敏]", text)
    return LONG_DIGITS_RE.sub("[编号脱敏]", text)


def classify(text: str) -> list[str]:
    return [theme for theme, _sev, words in THEME_KEYWORDS
            if any(w in text for w in words)]


def severity_for(theme: str, count: int, has_rating1: bool) -> str:
    fixed = {t: s for t, s, _w in THEME_KEYWORDS if s}
    if theme in fixed:
        return fixed[theme]
    if count >= 3 or has_rating1:
        return "P1"
    return "P2"


def fail(message: str, code: int = 2) -> int:
    print(f"error: {message}", file=sys.stderr)
    return code


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="input CSV path, e.g. evals/fixtures/sample_reviews.csv")
    parser.add_argument("--output", required=True, help="output evidence CSV path")
    parser.add_argument("--json-output", default="", help="optional JSON summary path")
    args = parser.parse_args(argv)

    in_path, out_path = Path(args.input), Path(args.output)
    if in_path.suffix.lower() != ".csv":
        return fail("--input must be a .csv file (export/save the spreadsheet as CSV first)")
    if out_path.suffix.lower() != ".csv":
        return fail("--output must be a .csv path")
    if args.json_output and Path(args.json_output).suffix.lower() != ".json":
        return fail("--json-output must be a .json path")
    if not in_path.is_file():
        return fail(f"input file not found: {in_path}")

    warnings: list[str] = []
    try:
        with in_path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                return fail("input CSV has no header row")
            colmap: dict[str, str] = {}
            for raw in reader.fieldnames:
                key = HEADER_ALIASES.get((raw or "").strip())
                if key and key not in colmap:
                    colmap[key] = raw
            missing = [c for c in REQUIRED if c not in colmap]
            if missing:
                return fail(f"missing required column(s): {', '.join(missing)} "
                            f"(required: {', '.join(REQUIRED)}; Chinese aliases 门店/日期/评分/评价内容 also accepted)")
            rows = list(reader)
    except OSError as exc:
        return fail(f"could not read input: {exc}", code=1)

    if not rows:
        return fail("input CSV has no data rows")

    total_cells = len(rows) * len(REQUIRED)
    filled = 0
    invalid_rating = 0
    groups: dict[tuple[str, str], dict] = {}
    store_total: Counter = Counter()
    store_negative: Counter = Counter()
    theme_counts: Counter = Counter()
    negative_rows = 0

    for idx, row in enumerate(rows, start=2):
        vals = {c: (row.get(colmap[c]) or "").strip() for c in REQUIRED}
        filled += sum(1 for v in vals.values() if v)
        store = vals["store"] or "(门店未填写)"
        rating_raw = vals["rating"]
        try:
            rating = float(rating_raw)
            if not 1 <= rating <= 5:
                raise ValueError
        except ValueError:
            rating = None
            invalid_rating += 1
            if len(warnings) < 5:
                warnings.append(f"row {idx}: rating missing/invalid ({rating_raw!r})")
        text = vals["review_text"]
        if rating is None:
            is_negative = any(h in text for h in NEGATIVE_TEXT_HINTS)
        else:
            is_negative = rating <= 2
        store_total[store] += 1
        if not is_negative:
            continue
        negative_rows += 1
        store_negative[store] += 1
        matched = classify(text)
        primary = matched[0] if matched else "其他待复核"
        theme_counts[primary] += 1
        g = groups.setdefault((store, primary), {
            "store": store, "primary_theme": primary,
            "all_themes": matched or ["其他待复核"],
            "negative_count": 0, "has_rating1": False,
            "dates": [], "sample": "",
        })
        g["negative_count"] += 1
        g["has_rating1"] = g["has_rating1"] or rating == 1
        if vals["date"]:
            g["dates"].append(vals["date"])
        if not g["sample"] and text:
            g["sample"] = redact(text)[:80]

    if negative_rows == 0:
        warnings.append("no negative reviews found (rating <= 2); evidence table will be empty")

    out_rows = []
    for (store, theme), g in groups.items():
        sev = severity_for(theme, g["negative_count"], g["has_rating1"])
        out_rows.append({
            "store": store,
            "primary_theme": theme,
            "matched_themes": "/".join(dict.fromkeys(g["all_themes"])),
            "negative_count": g["negative_count"],
            "store_total_reviews": store_total[store],
            "store_negative_rate_pct": round(100 * store_negative[store] / store_total[store], 1),
            "share_of_all_negatives_pct": round(100 * g["negative_count"] / negative_rows, 1) if negative_rows else 0,
            "severity": sev,
            "first_seen": min(g["dates"]) if g["dates"] else "",
            "last_seen": max(g["dates"]) if g["dates"] else "",
            "sample_review_redacted": g["sample"],
            "root_cause_to_fill": "",
            "action_to_fill": "",
            "owner_role_to_fill": "",
            "deadline_to_fill": "",
            "verification_to_fill": "",
        })
    severity_rank = {"P0": 0, "P1": 1, "P2": 2}
    out_rows.sort(key=lambda r: (severity_rank.get(r["severity"], 9),
                                 -r["negative_count"], r["store"], r["primary_theme"]))

    fieldnames = list(out_rows[0].keys()) if out_rows else [
        "store", "primary_theme", "matched_themes", "negative_count",
        "store_total_reviews", "store_negative_rate_pct",
        "share_of_all_negatives_pct", "severity", "first_seen", "last_seen",
        "sample_review_redacted", "root_cause_to_fill", "action_to_fill",
        "owner_role_to_fill", "deadline_to_fill", "verification_to_fill"]
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(out_rows)
    except OSError as exc:
        return fail(f"could not write output: {exc}", code=1)

    # Output verification: re-read and confirm the header survived.
    try:
        with out_path.open(newline="", encoding="utf-8") as fh:
            check = csv.DictReader(fh)
            written = list(check)
            if check.fieldnames != fieldnames:
                return fail("output verification failed: header mismatch", code=1)
    except OSError as exc:
        return fail(f"output verification failed: {exc}", code=1)

    completeness = round(100 * filled / total_cells, 1) if total_cells else 0.0
    summary = {
        "total_rows": len(rows),
        "negative_rows": negative_rows,
        "negative_rate_pct": round(100 * negative_rows / len(rows), 1),
        "required_fields": REQUIRED,
        "completeness_pct": completeness,
        "invalid_rating_rows": invalid_rating,
        "by_theme_negative": dict(theme_counts.most_common()),
        "by_store_total": dict(store_total),
        "by_store_negative": dict(store_negative),
        "warnings": warnings,
        "output_rows": len(written),
    }
    if args.json_output:
        try:
            jpath = Path(args.json_output)
            jpath.parent.mkdir(parents=True, exist_ok=True)
            jpath.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as exc:
            return fail(f"could not write JSON summary: {exc}", code=1)

    print(f"rows={len(rows)} negative={negative_rows} groups={len(written)} "
          f"completeness={completeness}% output={out_path}")
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
