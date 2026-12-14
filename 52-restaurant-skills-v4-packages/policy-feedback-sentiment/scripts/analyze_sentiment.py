#!/usr/bin/env python3
"""Analyze sentiment in headquarters-policy feedback text (stdlib only).

Reads a CSV/TSV/JSON/TXT feedback file, scores each text with a transparent
Chinese/English lexicon (longest-phrase match, simple negation flip), and
writes summary.json plus labeled.csv to the output directory.

Exit codes: 0 = success (warnings may be present in summary.json),
2 = input/usage error, 1 = output/write failure.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

# Longest phrase wins at each position; polarity +1 positive / -1 negative.
LEXICON = [
    # multi-char negatives first so they win over their positive substrings
    ("不支持", -1), ("不满意", -1), ("不理解", -1), ("不配合", -1),
    ("不合理", -1), ("不清楚", -1), ("不明确", -1), ("不及时", -1),
    ("不方便", -1), ("做不到", -1), ("完不成", -1),
    ("执行不了", -1), ("落不了地", -1), ("跟不上", -1), ("没办法", -1),
    ("没培训", -1), ("培训不够", -1), ("人手不足", -1), ("资源不足", -1),
    ("没时间", -1), ("难落地", -1), ("难执行", -1), ("没问题", 1),
    ("解决了", 1), ("dissatisfied", -1), ("confusing", -1),
    ("confused", -1), ("oppose", -1), ("opposed", -1), ("refuse", -1),
    ("reject", -1), ("complaint", -1), ("difficult", -1), ("unclear", -1),
    ("unreasonable", -1), ("inconvenient", -1), ("ineffective", -1),
    ("negative", -1), ("burden", -1),
    ("反对", -1), ("抵触", -1), ("抵制", -1), ("拒绝", -1), ("不满", -1),
    ("投诉", -1), ("抱怨", -1), ("困难", -1), ("混乱", -1), ("麻烦", -1),
    ("质疑", -1), ("压力", -1), ("为难", -1), ("不行", -1), ("差", -1),
    ("烦", -1), ("累", -1),
    ("满意", 1), ("支持", 1), ("认可", 1), ("理解", 1), ("欢迎", 1),
    ("配合", 1), ("顺利", 1), ("清楚", 1), ("明确", 1), ("合理", 1),
    ("及时", 1), ("高效", 1), ("方便", 1), ("有效", 1), ("改善", 1),
    ("赞成", 1), ("同意", 1), ("积极", 1), ("放心", 1), ("安心", 1),
    ("不错", 1), ("好", 1),
    ("satisfied", 1), ("support", 1), ("supported", 1), ("approve", 1),
    ("agree", 1), ("welcome", 1), ("clear", 1), ("effective", 1),
    ("convenient", 1), ("timely", 1), ("helpful", 1), ("positive", 1),
]
LEXICON.sort(key=lambda item: -len(item[0]))
NEGATORS = ("不", "没", "无", "非", "未", "别")
TEXT_CANDIDATES = [
    "text", "feedback_text", "feedback", "content", "comment", "opinion",
    "原文", "反馈文本", "反馈内容", "反馈", "内容", "意见",
]


class InputError(Exception):
    pass


def score_text(text: str) -> tuple[int, int, int, bool]:
    """Return (score, pos_hits, neg_hits, mixed) for one feedback text."""
    low = text.lower()
    pos = neg = 0
    i = 0
    while i < len(text):
        matched = None
        for phrase, polarity in LEXICON:
            size = len(phrase)
            if low[i:i + size] != phrase:
                continue
            if phrase.isascii():
                before = low[i - 1] if i > 0 else " "
                after = low[i + size] if i + size < len(low) else " "
                if before.isalpha() or after.isalpha():
                    continue
            matched = (phrase, polarity)
            break
        if not matched:
            i += 1
            continue
        phrase, polarity = matched
        window = text[max(0, i - 3):i]
        if any(n in window for n in NEGATORS):
            polarity = -polarity
        if polarity > 0:
            pos += 1
        else:
            neg += 1
        i += len(phrase)
    score = pos - neg
    return score, pos, neg, pos > 0 and neg > 0


def label_of(score: int) -> str:
    if score > 0:
        return "positive"
    if score < 0:
        return "negative"
    return "neutral"


def load_rows(path: Path) -> tuple[list[dict], str | None]:
    """Load [] of record dicts; second value is the text column used."""
    suffix = path.suffix.lower()
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise InputError(f"cannot read input file: {exc}") from exc
    if suffix in (".csv", ".tsv"):
        delimiter = "\t" if suffix == ".tsv" else ","
        reader = csv.DictReader(raw.splitlines(), delimiter=delimiter)
        if not reader.fieldnames:
            raise InputError("empty input: no header row found")
        rows = [dict(r) for r in reader]
        return rows, None
    if suffix == ".json":
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise InputError(f"invalid JSON: {exc}") from exc
        if isinstance(data, dict):
            for key in ("records", "data", "cases"):
                if isinstance(data.get(key), list):
                    data = data[key]
                    break
            else:
                raise InputError(
                    "JSON must be a list of records or an object with "
                    "records/data/cases list")
        if not isinstance(data, list) or not data:
            raise InputError("JSON input has no records")
        rows = []
        for item in data:
            if isinstance(item, str):
                rows.append({"text": item})
            elif isinstance(item, dict):
                rows.append({str(k): v for k, v in item.items()})
            else:
                raise InputError("each JSON record must be an object or string")
        return rows, None
    if suffix == ".txt":
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        if not lines:
            raise InputError("text input has no non-empty lines")
        return [{"text": ln} for ln in lines], "text"
    raise InputError(
        f"unsupported input format '{suffix or '(none)'}': "
        "use .csv/.tsv/.json/.txt (convert spreadsheets to CSV first)")


def pick_text_column(rows: list[dict], forced: str | None) -> str:
    columns = list(rows[0].keys())
    if forced:
        if forced not in columns:
            raise InputError(
                f"text column '{forced}' not found; columns are: {columns}")
        return forced
    lowered = {c.lower(): c for c in columns}
    for cand in TEXT_CANDIDATES:
        if cand in lowered:
            return lowered[cand]
    raise InputError(
        f"no feedback text column found (tried {TEXT_CANDIDATES}); "
        f"columns are: {columns}. Re-run with --text-column <name>")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Score HQ-policy feedback sentiment; write summary.json + labeled.csv")
    ap.add_argument("--input", required=True, help="feedback file (.csv/.tsv/.json/.txt)")
    ap.add_argument("--output-dir", default="sentiment_output",
                    help="directory for summary.json and labeled.csv (default: sentiment_output)")
    ap.add_argument("--text-column", default=None,
                    help="column holding feedback text (auto-detected if omitted)")
    ap.add_argument("--group-by", default=None,
                    help="comma-separated column(s) to summarize by, e.g. store,policy_topic")
    args = ap.parse_args(argv)

    in_path = Path(args.input)
    if not in_path.is_file():
        print(f"error: input file not found: {args.input}", file=sys.stderr)
        return 2
    try:
        rows, _ = load_rows(in_path)
        text_col = pick_text_column(rows, args.text_column)
        group_cols = []
        if args.group_by:
            group_cols = [c.strip() for c in args.group_by.split(",") if c.strip()]
            missing = [c for c in group_cols if c not in rows[0]]
            if missing:
                raise InputError(
                    f"group-by column(s) not found: {missing}; "
                    f"columns are: {list(rows[0].keys())}")
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    labeled = []
    scores = []
    empty = 0
    for idx, row in enumerate(rows, start=1):
        text = str(row.get(text_col) or "").strip()
        if not text:
            empty += 1
            continue
        score, pos, neg, mixed = score_text(text)
        scores.append(score)
        rec = {
            "row_id": idx,
            "label": label_of(score),
            "score": score,
            "positive_hits": pos,
            "negative_hits": neg,
            "mixed": str(mixed).lower(),
            "text": text,
        }
        for col in group_cols:
            rec[col] = str(row.get(col) or "").strip() or "(empty)"
        labeled.append(rec)
    if not labeled:
        print("error: no rows with non-empty feedback text", file=sys.stderr)
        return 2

    counts = Counter(r["label"] for r in labeled)
    total_valid = len(labeled)
    completeness = round(total_valid / len(rows), 4) if rows else 0.0
    mean_score = round(sum(scores) / total_valid, 4)
    warnings = []
    if completeness < 0.95:
        warnings.append(
            f"text completeness {completeness:.1%} < 95%: {empty} empty row(s) excluded")
    if total_valid < 30:
        warnings.append(
            f"small sample n={total_valid} (<30): rates are unstable; "
            "report counts alongside percentages")
    summary = {
        "input_file": in_path.name,
        "text_column": text_col,
        "total_rows": len(rows),
        "valid_rows": total_valid,
        "empty_rows": empty,
        "completeness": completeness,
        "counts": {k: counts.get(k, 0) for k in ("positive", "negative", "neutral")},
        "positive_rate": round(counts.get("positive", 0) / total_valid, 4),
        "negative_rate": round(counts.get("negative", 0) / total_valid, 4),
        "neutral_rate": round(counts.get("neutral", 0) / total_valid, 4),
        "net_sentiment": round(
            (counts.get("positive", 0) - counts.get("negative", 0)) / total_valid, 4),
        "mean_score": mean_score,
        "mixed_rows": sum(1 for r in labeled if r["mixed"] == "true"),
        "warnings": warnings,
    }
    if group_cols:
        by_group: dict[str, dict[str, dict]] = {}
        grouped: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
        for rec in labeled:
            for col in group_cols:
                grouped[col][rec[col]].append(rec)
        for col in group_cols:
            by_group[col] = {}
            for value, recs in sorted(grouped[col].items()):
                c = Counter(r["label"] for r in recs)
                n = len(recs)
                by_group[col][value] = {
                    "n": n,
                    "positive": c.get("positive", 0),
                    "negative": c.get("negative", 0),
                    "neutral": c.get("neutral", 0),
                    "positive_rate": round(c.get("positive", 0) / n, 4),
                    "negative_rate": round(c.get("negative", 0) / n, 4),
                    "net_sentiment": round(
                        (c.get("positive", 0) - c.get("negative", 0)) / n, 4),
                }
        summary["by_group"] = by_group

    out_dir = Path(args.output_dir)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        summary_path = out_dir / "summary.json"
        labeled_path = out_dir / "labeled.csv"
        summary_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        fieldnames = list(labeled[0].keys())
        with labeled_path.open("w", newline="", encoding="utf-8-sig") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(labeled)
        # Output validation: files exist, JSON reloads, row count matches.
        reloaded = json.loads(summary_path.read_text(encoding="utf-8"))
        with labeled_path.open(newline="", encoding="utf-8-sig") as fh:
            written = list(csv.DictReader(fh))
        if reloaded.get("valid_rows") != total_valid or len(written) != total_valid:
            raise OSError("output validation failed: row count mismatch")
        if summary_path.stat().st_size == 0 or labeled_path.stat().st_size == 0:
            raise OSError("output validation failed: empty output file")
    except (OSError, json.JSONDecodeError, csv.Error) as exc:
        print(f"error: failed to write/validate output: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"wrote {summary_path} and {labeled_path} ({total_valid} labeled rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
