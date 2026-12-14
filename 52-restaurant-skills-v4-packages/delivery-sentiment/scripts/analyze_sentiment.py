#!/usr/bin/env python3
"""Analyze delivery-review sentiment trends (standard library only).

Reads a review export (CSV or a JSON array of objects), labels each review
from its star rating first and its text second, aggregates daily/platform/
topic trends, and compares the most recent window with the equal-length
window before it. Writes sentiment_summary.json, sentiment_daily.csv and
sentiment_report.md to the output directory and re-reads them to verify.

Exit codes: 0 = success; 2 = input/validation error (missing file, missing
required fields, empty or unparseable input); 1 = output/write failure.
(argparse itself also exits 2 on bad arguments.)
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

DATE_ALIASES = ["date", "review_date", "created_at", "comment_date",
                "评价日期", "评论日期", "日期", "时间"]
RATING_ALIASES = ["rating", "score", "star", "stars", "评分", "星级", "评价星级"]
TEXT_ALIASES = ["content", "review_text", "text", "comment",
                "评价内容", "评论内容", "内容", "评价"]
PLATFORM_ALIASES = ["platform", "平台"]
STORE_ALIASES = ["store", "store_name", "门店", "门店名称"]

# Longer phrases first so e.g. 不好吃 wins over the 好吃 inside it.
POS_WORDS = ["很好吃", "非常好吃", "好吃", "热乎", "分量足", "包装完好", "完好",
             "干净", "卫生", "新鲜", "入味", "酥脆", "香", "不错", "满意",
             "喜欢", "推荐", "快", "准时", "态度好", "热情", "划算", "超值",
             "delicious", "tasty", "fresh", "fast"]
NEG_WORDS = ["难吃死了", "不好吃", "难吃", "没味道", "没味", "太咸", "咸",
             "太淡", "油腻", "不新鲜", "不干净", "脏", "异物", "超时", "迟到",
             "太慢", "慢", "凉了", "凉透", "凉", "冷了", "冷", "漏汤", "漏",
             "洒", "破损", "态度差", "量少", "terrible", "awful", "cold",
             "slow", "late", "dirty", "rude", "leaked", "salty", "bad"]
NEGATIONS = ("不", "没", "无", "别", "从不")

TOPICS = {
    "food_taste": ["好吃", "难吃", "不好吃", "口味", "咸", "淡", "油腻", "香",
                   "入味", "没味", "没味道", "食材", "新鲜"],
    "portion": ["分量", "份量", "量少", "量大"],
    "delivery_speed": ["配送", "骑手", "送达", "超时", "迟到", "准时", "慢",
                       "等了", "等待"],
    "temperature": ["凉", "冷", "热乎", "温热", "冰的", "冰"],
    "packaging": ["包装", "漏", "洒", "破损", "完好", "封口"],
    "service": ["态度", "客服", "回复", "服务", "回应"],
    "hygiene": ["干净", "脏", "卫生", "异物", "头发"],
    "value": ["划算", "超值", "性价比", "便宜", "太贵"],
}


class InputError(Exception):
    pass


def pick(row, aliases):
    for name in aliases:
        if name in row and row[name] is not None and str(row[name]).strip() != "":
            return str(row[name]).strip()
    return ""


def parse_date(raw):
    raw = raw.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
                "%Y/%m/%d %H:%M", "%Y/%m/%d %H:%M:%S"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(raw).date()
    except ValueError:
        return None


def text_sentiment(text):
    """Return (score in [-1, 1], pos_hits, neg_hits) using a phrase lexicon."""
    low = text.lower()
    spans = []
    pos = neg = 0
    candidates = [(w, 1) for w in POS_WORDS] + [(w, -1) for w in NEG_WORDS]
    candidates.sort(key=lambda item: -len(item[0]))
    for word, polarity in candidates:
        start = 0
        while True:
            idx = low.find(word, start)
            if idx < 0:
                break
            start = idx + len(word)
            if any(idx >= s and idx < e for s, e in spans):
                continue  # inside a longer match already counted
            spans.append((idx, idx + len(word)))
            before = low[max(0, idx - 3):idx]
            if any(n in before for n in NEGATIONS):
                polarity = -polarity
            if polarity > 0:
                pos += 1
            else:
                neg += 1
    if pos + neg == 0:
        return 0.0, 0, 0
    return round((pos - neg) / (pos + neg), 3), pos, neg


def star_label(rating):
    if rating is None:
        return None
    if rating >= 4:
        return "positive"
    if rating <= 2:
        return "negative"
    return "neutral"


def load_rows(path):
    if not path.is_file():
        raise InputError(f"input file not found: {path}")
    suffix = path.suffix.lower()
    try:
        if suffix == ".csv":
            with path.open(newline="", encoding="utf-8-sig") as fh:
                return list(csv.DictReader(fh))
        if suffix == ".json":
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("reviews"), list):
                data = data["reviews"]
            if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
                raise InputError("JSON input must be an array of review objects")
            return data
    except (OSError, UnicodeDecodeError) as exc:
        raise InputError(f"cannot read input: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise InputError(f"invalid JSON input: {exc}") from exc
    raise InputError(f"unsupported input suffix '{suffix}' (use .csv or .json)")


def normalize(rows):
    if not rows:
        raise InputError("input contains no review rows")
    sample = rows[0]
    has_date = any(a in sample for a in DATE_ALIASES)
    has_rating = any(a in sample for a in RATING_ALIASES)
    has_text = any(a in sample for a in TEXT_ALIASES)
    missing = []
    if not has_date:
        missing.append("date (one of: " + ", ".join(DATE_ALIASES) + ")")
    if not (has_rating or has_text):
        missing.append("rating or text (one of: " + ", ".join(RATING_ALIASES + TEXT_ALIASES) + ")")
    if missing:
        raise InputError("missing required field(s): " + "; ".join(missing))

    reviews, bad_dates, scaled = [], 0, False
    for i, row in enumerate(rows, start=1):
        raw_date = pick(row, DATE_ALIASES)
        day = parse_date(raw_date) if raw_date else None
        if day is None:
            bad_dates += 1
            continue
        rating = None
        raw_rating = pick(row, RATING_ALIASES)
        if raw_rating:
            try:
                rating = float(raw_rating)
            except ValueError:
                raise InputError(f"row {i}: rating '{raw_rating}' is not numeric") from None
            if 5 < rating <= 100:  # percent-style scale -> rescale to 1-5
                rating = round(rating / 20.0, 2)
                scaled = True
            elif rating < 0 or rating > 100:
                raise InputError(f"row {i}: rating {rating} out of range")
        text = pick(row, TEXT_ALIASES)
        score, pos_hits, neg_hits = text_sentiment(text) if text else (0.0, 0, 0)
        if pos_hits + neg_hits == 0:
            text_label = None
        elif score > 0.15:
            text_label = "positive"
        elif score < -0.15:
            text_label = "negative"
        else:
            text_label = "neutral"
        label = star_label(rating) or text_label
        discordant = bool(
            star_label(rating) == "positive" and text_label == "negative"
            or star_label(rating) == "negative" and text_label == "positive"
        )
        low_text = text.lower()
        topics = [name for name, kws in TOPICS.items() if any(k in low_text for k in kws)]
        reviews.append({
            "row": i, "date": day.isoformat(), "platform": pick(row, PLATFORM_ALIASES) or "未标注",
            "store": pick(row, STORE_ALIASES), "rating": rating, "text": text,
            "text_score": score, "text_label": text_label, "label": label,
            "discordant": discordant, "topics": topics,
            "topic_negative": bool(topics) and (label == "negative" or text_label == "negative"),
        })
    if not reviews:
        raise InputError("no rows with a parseable date; check the date column format")
    if bad_dates > max(0, int(0.2 * len(rows))):
        raise InputError(f"{bad_dates} rows have unparseable dates (>20%); fix the date column")
    return reviews, {"bad_date_rows_skipped": bad_dates, "rating_rescaled_from_percent": scaled}


def rate(counts, key):
    n = counts["labelled"]
    return round(counts[key] / n, 4) if n else 0.0


def summarize(reviews):
    counts = Counter(r["label"] for r in reviews if r["label"])
    labelled = sum(counts.values())
    ratings = [r["rating"] for r in reviews if r["rating"] is not None]
    summary = {
        "total_reviews": len(reviews),
        "labelled_reviews": labelled,
        "unlabelled_reviews": len(reviews) - labelled,
        "positive_rate": rate({"labelled": labelled, "positive": counts["positive"]}, "positive"),
        "negative_rate": rate({"labelled": labelled, "negative": counts["negative"]}, "negative"),
        "neutral_rate": rate({"labelled": labelled, "neutral": counts["neutral"]}, "neutral"),
        "avg_rating": round(sum(ratings) / len(ratings), 3) if ratings else None,
        "discordant_reviews": sum(1 for r in reviews if r["discordant"]),
    }
    return summary


def compare_windows(reviews, recent_days):
    days = sorted({r["date"] for r in reviews})
    if not days:
        return {"status": "insufficient", "reason": "no dates"}
    end = date.fromisoformat(days[-1])
    recent_start = end - timedelta(days=recent_days - 1)
    prior_end = recent_start - timedelta(days=1)
    prior_start = prior_end - timedelta(days=recent_days - 1)
    recent = [r for r in reviews if r["date"] >= recent_start.isoformat()]
    prior = [r for r in reviews if prior_start.isoformat() <= r["date"] <= prior_end.isoformat()]
    if not prior:
        return {"status": "insufficient", "recent_days": recent_days,
                "recent_window": [recent_start.isoformat(), end.isoformat()],
                "reason": "no reviews in the prior equal-length window; do not compare"}
    rs, ps = summarize(recent), summarize(prior)
    return {
        "status": "ok", "recent_days": recent_days,
        "recent_window": [recent_start.isoformat(), end.isoformat()],
        "prior_window": [prior_start.isoformat(), prior_end.isoformat()],
        "recent": rs, "prior": ps,
        "delta_positive_rate_pp": round((rs["positive_rate"] - ps["positive_rate"]) * 100, 2),
        "delta_negative_rate_pp": round((rs["negative_rate"] - ps["negative_rate"]) * 100, 2),
        "delta_avg_rating": (round(rs["avg_rating"] - ps["avg_rating"], 3)
                             if rs["avg_rating"] is not None and ps["avg_rating"] is not None else None),
    }


def build_report(summary, daily, platforms, topics, comparison, warnings, source_name, quality):
    lines = [
        "# 外卖评价情感趋势报告", "",
        f"- 数据文件: {source_name}（仅文件名）",
        f"- 覆盖日期: {daily[0]['date']} 至 {daily[-1]['date']}，共 {len(daily)} 天",
        f"- 评价总数: {summary['total_reviews']}，已标注情感: {summary['labelled_reviews']}，"
        f"未标注: {summary['unlabelled_reviews']}",
        f"- 正面率: {summary['positive_rate']:.1%}；负面率: {summary['negative_rate']:.1%}；"
        f"中性率: {summary['neutral_rate']:.1%}",
        f"- 平均评分: {summary['avg_rating'] if summary['avg_rating'] is not None else '无评分'}",
        f"- 星级与文本情感不一致: {summary['discordant_reviews']} 条（见下方示例，需人工抽查）",
        f"- 数据质量: 日期无法解析跳过 {quality['bad_date_rows_skipped']} 行；"
        f"评分由百分制缩放: {'是' if quality['rating_rescaled_from_percent'] else '否'}",
        "", "## 窗口对比（最近窗口 vs 之前等长窗口）", "",
    ]
    if comparison["status"] == "ok":
        r, p = comparison["recent"], comparison["prior"]
        lines += [
            f"- 最近窗口 {comparison['recent_window'][0]} 至 {comparison['recent_window'][1]}: "
            f"正面率 {r['positive_rate']:.1%}，负面率 {r['negative_rate']:.1%}，平均评分 {r['avg_rating']}",
            f"- 之前窗口 {comparison['prior_window'][0]} 至 {comparison['prior_window'][1]}: "
            f"正面率 {p['positive_rate']:.1%}，负面率 {p['negative_rate']:.1%}，平均评分 {p['avg_rating']}",
            f"- 变化: 正面率 {comparison['delta_positive_rate_pp']:+.2f} 个百分点，"
            f"负面率 {comparison['delta_negative_rate_pp']:+.2f} 个百分点，"
            f"平均评分 {comparison['delta_avg_rating']:+.3f}" if comparison["delta_avg_rating"] is not None else
            f"- 变化: 正面率 {comparison['delta_positive_rate_pp']:+.2f} 个百分点，"
            f"负面率 {comparison['delta_negative_rate_pp']:+.2f} 个百分点",
            "- 注: 评价文本只能定位投诉话题，不能单独证明成因；配送成因须再核对配送时长等运营数据。",
        ]
    else:
        lines.append(f"- 无法对比: {comparison.get('reason', 'insufficient')}")
    lines += ["", "## 每日趋势", "",
              "| 日期 | 评价数 | 已标注 | 正面率 | 负面率 | 平均评分 | 文本不一致 |",
              "|---|---|---|---|---|---|---|"]
    for d in daily:
        lines.append(f"| {d['date']} | {d['reviews']} | {d['labelled']} | "
                     f"{d['positive_rate']:.1%} | {d['negative_rate']:.1%} | "
                     f"{d['avg_rating'] if d['avg_rating'] is not None else '-'} | {d['discordant']} |")
    lines += ["", "## 按平台", "",
              "| 平台 | 评价数 | 已标注 | 正面率 | 负面率 | 平均评分 |", "|---|---|---|---|---|---|"]
    for name, s in platforms.items():
        lines.append(f"| {name} | {s['total_reviews']} | {s['labelled_reviews']} | "
                     f"{s['positive_rate']:.1%} | {s['negative_rate']:.1%} | "
                     f"{s['avg_rating'] if s['avg_rating'] is not None else '-'} |")
    lines += ["", "## 负面话题提及", "",
              "| 话题 | 提及数 | 负面提及 | 话题内负面占比 |", "|---|---|---|---|"]
    for name, t in sorted(topics.items(), key=lambda kv: -kv[1]["negative_mentions"]):
        share = (t["negative_mentions"] / t["mentions"]) if t["mentions"] else 0.0
        lines.append(f"| {name} | {t['mentions']} | {t['negative_mentions']} | {share:.1%} |")
    if warnings:
        lines += ["", "## 警告（结论前先处理）", ""] + [f"- {w}" for w in warnings]
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Analyze delivery-review sentiment trends.")
    ap.add_argument("--input", required=True, help="review export .csv or .json (path supplied by the user)")
    ap.add_argument("--output-dir", required=True, help="directory for the three output files")
    ap.add_argument("--recent-days", type=int, default=7,
                    help="length of the most-recent comparison window in calendar days (default 7)")
    args = ap.parse_args(argv)
    if args.recent_days < 1:
        ap.error("--recent-days must be >= 1")

    try:
        rows = load_rows(Path(args.input))
        reviews, quality = normalize(rows)
    except InputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    summary = summarize(reviews)
    by_day = defaultdict(list)
    for r in reviews:
        by_day[r["date"]].append(r)
    daily = []
    thin_days = 0
    for day in sorted(by_day):
        s = summarize(by_day[day])
        daily.append({"date": day, "reviews": s["total_reviews"], "labelled": s["labelled_reviews"],
                      "positive_rate": s["positive_rate"], "negative_rate": s["negative_rate"],
                      "avg_rating": s["avg_rating"], "discordant": s["discordant_reviews"]})
        if s["labelled_reviews"] < 10:
            thin_days += 1
    platforms = {}
    by_platform = defaultdict(list)
    for r in reviews:
        by_platform[r["platform"]].append(r)
    for name in sorted(by_platform):
        platforms[name] = summarize(by_platform[name])
    topics = {}
    for name in TOPICS:
        mentioned = [r for r in reviews if name in r["topics"]]
        if mentioned:
            topics[name] = {"mentions": len(mentioned),
                            "negative_mentions": sum(1 for r in mentioned if r["topic_negative"])}
    texts = Counter(r["text"] for r in reviews if r["text"])
    duplicate_texts = sum(c - 1 for c in texts.values() if c > 1)
    warnings = []
    span_days = (date.fromisoformat(daily[-1]["date"]) - date.fromisoformat(daily[0]["date"])).days + 1
    if span_days < 14:
        warnings.append(f"覆盖不足14天（{span_days}天），趋势结论只能描述本期、不能外推。")
    if thin_days:
        warnings.append(f"{thin_days} 天已标注评价少于10条，单日比率波动大，不要逐日下结论。")
    if summary["labelled_reviews"] and summary["discordant_reviews"] / summary["labelled_reviews"] > 0.15:
        warnings.append("星级与文本情感不一致占比超过15%，先抽查原文再引用正面/负面率。")
    if duplicate_texts:
        warnings.append(f"完全重复的评价文本 {duplicate_texts} 条（超出第一条的部分），核查重复导出或刷评后再算趋势。")
    if summary["unlabelled_reviews"] / max(1, summary["total_reviews"]) > 0.1:
        warnings.append("未标注（无评分且文本无情感词）占比超过10%，分母口径须在报告中说明。")
    comparison = compare_windows(reviews, args.recent_days)
    discordant_examples = [
        {"date": r["date"], "platform": r["platform"], "rating": r["rating"],
         "text": r["text"][:80], "text_label": r["text_label"]}
        for r in reviews if r["discordant"]
    ][:5]
    payload = {
        "source_file": Path(args.input).name, "summary": summary, "comparison": comparison,
        "daily": daily, "platforms": platforms, "topics": topics, "warnings": warnings,
        "data_quality": quality, "discordant_examples": discordant_examples,
    }

    out_dir = Path(args.output_dir)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        json_path = out_dir / "sentiment_summary.json"
        csv_path = out_dir / "sentiment_daily.csv"
        md_path = out_dir / "sentiment_report.md"
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        with csv_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(daily[0].keys()))
            writer.writeheader()
            writer.writerows(daily)
        md_path.write_text(
            build_report(summary, daily, platforms, topics, comparison, warnings,
                         Path(args.input).name, quality), encoding="utf-8")
        # Output validation: re-read what was written before claiming success.
        reloaded = json.loads(json_path.read_text(encoding="utf-8"))
        with csv_path.open(newline="", encoding="utf-8") as fh:
            csv_rows = list(csv.DictReader(fh))
        if reloaded["summary"]["total_reviews"] != summary["total_reviews"] or len(csv_rows) != len(daily):
            raise OSError("output validation failed: row counts do not match the analysis")
        if md_path.stat().st_size < 200:
            raise OSError("output validation failed: report is unexpectedly small")
    except OSError as exc:
        print(f"ERROR: cannot write/validate outputs: {exc}", file=sys.stderr)
        return 1

    print(f"OK: {summary['total_reviews']} reviews, {len(daily)} days -> {out_dir}")
    print(f"positive_rate={summary['positive_rate']:.1%} negative_rate={summary['negative_rate']:.1%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
