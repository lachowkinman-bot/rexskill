#!/usr/bin/env python3
"""Screen restaurant staff ideas with a transparent, deterministic rubric.

Reads a CSV of staff-submitted ideas with 1-5 scores for impact,
feasibility, effort and risk, flags duplicate titles, applies a
food-safety/compliance hold for the highest-risk ideas, grades the
rest, and writes a sorted CSV plus a JSON summary.

Usage (relative paths supplied by the caller):
  python scripts/screen_ideas.py --input path/to/ideas.csv --output-dir path/to/out

Exit codes: 0 = success, 2 = input/validation error, 1 = output I/O error.
Only the Python standard library is used.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

REQUIRED_COLUMNS = [
    "idea_id",
    "title",
    "submitter",
    "category",
    "description",
    "impact",
    "feasibility",
    "effort",
    "risk",
]
SCORE_COLUMNS = ["impact", "feasibility", "effort", "risk"]
WEIGHTS = {"impact": 0.35, "feasibility": 0.30, "effort": 0.20, "risk": 0.15}
OUTPUT_COLUMNS = REQUIRED_COLUMNS + [
    "score",
    "grade",
    "decision",
    "duplicate_of",
    "safety_review",
]


def normalize_title(title: str) -> str:
    """Lowercase and strip whitespace/punctuation for duplicate detection."""
    return re.sub(r"[\s，。“”'‘’、；：:()（）【】\[\]\-—_]+", "", title.strip().lower())


def compute_score(scores: dict[str, float]) -> float:
    """Weighted score on a 0-100 scale; effort/risk count in reverse.

    impact 35% + feasibility 30% + (6-effort) 20% + (6-risk) 15%,
    each sub-score on 1-5, rescaled to 0-100.
    """
    weighted = (
        scores["impact"] * WEIGHTS["impact"]
        + scores["feasibility"] * WEIGHTS["feasibility"]
        + (6 - scores["effort"]) * WEIGHTS["effort"]
        + (6 - scores["risk"]) * WEIGHTS["risk"]
    )
    return round(weighted / 5 * 100, 1)


def grade_for(score: float) -> str:
    if score >= 80:
        return "A"
    if score >= 65:
        return "B"
    if score >= 50:
        return "C"
    return "D"


def decision_for(grade: str, duplicate_of: str, safety_review: bool) -> str:
    if duplicate_of:
        return f"合并至 {duplicate_of}，不单独试点"
    if safety_review:
        return "安全合规复核（不直接试点）"
    return {
        "A": "优先试点",
        "B": "小范围试点或细化后试点",
        "C": "储备，待细化或合并",
        "D": "暂不采纳（仍需向提交人反馈理由）",
    }[grade]


def screen_rows(rows: list[dict[str, str]]) -> list[dict[str, object]]:
    seen_titles: dict[str, str] = {}
    screened: list[dict[str, object]] = []
    for row in rows:
        scores = {col: float(row[col]) for col in SCORE_COLUMNS}
        score = compute_score(scores)
        grade = grade_for(score)
        key = normalize_title(row["title"])
        duplicate_of = seen_titles.get(key, "")
        if not duplicate_of:
            seen_titles[key] = row["idea_id"]
        safety_review = scores["risk"] >= 5
        screened.append(
            {
                **{col: row[col] for col in REQUIRED_COLUMNS},
                "score": score,
                "grade": grade,
                "decision": decision_for(grade, duplicate_of, safety_review),
                "duplicate_of": duplicate_of,
                "safety_review": "yes" if safety_review else "no",
            }
        )
    # Non-duplicates first by score; duplicates last, also by score.
    screened.sort(key=lambda r: (bool(r["duplicate_of"]), -float(r["score"]), str(r["idea_id"])))
    return screened


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Screen staff ideas (CSV in, graded CSV + JSON summary out)."
    )
    parser.add_argument("--input", required=True, help="input CSV path (caller-supplied)")
    parser.add_argument("--output-dir", required=True, help="output directory (caller-supplied)")
    args = parser.parse_args(argv)
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    input_path = Path(args.input)
    output_dir = Path(args.output_dir)

    if not input_path.is_file():
        print(f"error: input file not found: {input_path}", file=sys.stderr)
        return 2

    try:
        with input_path.open(encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            fieldnames = reader.fieldnames or []
            missing = [c for c in REQUIRED_COLUMNS if c not in fieldnames]
            if missing:
                print(f"error: missing required columns: {', '.join(missing)}", file=sys.stderr)
                return 2
            rows = [r for r in reader if any((v or "").strip() for v in r.values())]
    except OSError as exc:
        print(f"error: could not read input: {exc}", file=sys.stderr)
        return 2

    if not rows:
        print("error: input contains no data rows", file=sys.stderr)
        return 2

    errors: list[str] = []
    seen_ids: set[str] = set()
    for idx, row in enumerate(rows, start=2):
        idea_id = (row.get("idea_id") or "").strip()
        if not idea_id:
            errors.append(f"row {idx}: idea_id is empty")
        elif idea_id in seen_ids:
            errors.append(f"row {idx}: duplicate idea_id '{idea_id}'")
        seen_ids.add(idea_id)
        if not (row.get("title") or "").strip():
            errors.append(f"row {idx}: title is empty")
        for col in SCORE_COLUMNS:
            raw = (row.get(col) or "").strip()
            try:
                value = float(raw)
            except ValueError:
                errors.append(f"row {idx}: {col} is not a number: '{raw}'")
                continue
            if not 1 <= value <= 5:
                errors.append(f"row {idx}: {col} must be between 1 and 5: '{raw}'")
    if errors:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        return 2

    screened = screen_rows(rows)
    non_duplicates = [r for r in screened if not r["duplicate_of"]]
    grade_counts = {g: sum(1 for r in non_duplicates if r["grade"] == g) for g in "ABCD"}
    summary = {
        "total": len(screened),
        "duplicates": len(screened) - len(non_duplicates),
        "grade_counts_non_duplicates": grade_counts,
        "priority_pilot_ids": [
            r["idea_id"]
            for r in non_duplicates
            if r["grade"] == "A" and r["safety_review"] != "yes"
        ],
        "safety_review_ids": [r["idea_id"] for r in screened if r["safety_review"] == "yes"],
    }

    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        csv_path = output_dir / "screened_ideas.csv"
        json_path = output_dir / "screening_summary.json"
        with csv_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=OUTPUT_COLUMNS)
            writer.writeheader()
            writer.writerows(screened)
        json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError as exc:
        print(f"error: could not write output: {exc}", file=sys.stderr)
        return 1

    # Output validation: both files exist and the CSV row count matches.
    if not csv_path.is_file() or not json_path.is_file():
        print("error: output validation failed: output file missing", file=sys.stderr)
        return 1
    with csv_path.open(encoding="utf-8", newline="") as fh:
        written = sum(1 for _ in csv.DictReader(fh))
    if written != len(screened):
        print(f"error: output validation failed: wrote {written} rows, expected {len(screened)}", file=sys.stderr)
        return 1

    print(f"screened {len(screened)} ideas -> {csv_path}")
    print(f"summary -> {json_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
