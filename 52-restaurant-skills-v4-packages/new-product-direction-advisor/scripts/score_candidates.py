#!/usr/bin/env python3
"""Score restaurant new-product candidates deterministically.

Reads a CSV with one row per candidate. Every score is an integer or
decimal in [1, 5] supplied by the user (1 = weak evidence/fit, 5 = strong),
so missing or invented scores are never silently assumed: invalid input
exits with code 2 and a message on stderr.

Usage:
    python scripts/score_candidates.py --input evals/fixtures/sample_candidates.csv
    python scripts/score_candidates.py --input candidates.csv --output scores.json

Exit codes: 0 = scored and (if requested) output verified; 2 = bad input;
1 = output could not be written or verified.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

WEIGHTS = {
    "demand": 0.30,
    "margin": 0.20,
    "ops_fit": 0.20,
    "supply_stability": 0.10,
    "testability": 0.10,
    "low_cannibalization": 0.10,
}
REQUIRED_COLUMNS = ["candidate", *WEIGHTS]
VETO_TRUE = {"1", "true", "yes", "y"}
VETO_FALSE = {"", "0", "false", "no", "n"}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Score new-product candidates (1-5 per criterion, weighted total)."
    )
    parser.add_argument("--input", required=True, help="CSV file with candidate scores (forward-slash path).")
    parser.add_argument("--output", default="", help="Optional JSON output path; verified after writing.")
    return parser.parse_args(argv)


def load_rows(input_path: Path):
    """Return (rows, errors). Rows are dicts with float scores and a bool veto."""
    errors: list[str] = []
    rows: list[dict] = []
    if not input_path.is_file():
        return rows, [f"input file not found: {input_path}"]
    try:
        text = input_path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        return rows, [f"cannot read input file: {exc}"]
    reader = csv.DictReader(text.splitlines())
    if reader.fieldnames is None:
        return rows, ["input CSV has no header row"]
    missing = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
    if missing:
        return rows, [f"missing required column(s): {', '.join(missing)}"]

    seen: set[str] = set()
    for lineno, raw in enumerate(reader, start=2):
        candidate = (raw.get("candidate") or "").strip()
        if not candidate:
            errors.append(f"line {lineno}: candidate is empty")
            continue
        if candidate in seen:
            errors.append(f"line {lineno}: duplicate candidate '{candidate}'")
            continue
        seen.add(candidate)
        scores: dict[str, float] = {}
        for col in WEIGHTS:
            value = (raw.get(col) or "").strip()
            if not value:
                errors.append(f"line {lineno} ({candidate}): '{col}' is missing; supply a 1-5 score or remove the candidate")
                continue
            try:
                number = float(value)
            except ValueError:
                errors.append(f"line {lineno} ({candidate}): '{col}'={value!r} is not a number")
                continue
            if not 1.0 <= number <= 5.0:
                errors.append(f"line {lineno} ({candidate}): '{col}'={number} is outside 1-5")
                continue
            scores[col] = number
        veto_raw = (raw.get("veto") or "").strip().lower()
        if veto_raw in VETO_TRUE:
            veto = True
        elif veto_raw in VETO_FALSE:
            veto = False
        else:
            errors.append(f"line {lineno} ({candidate}): veto={veto_raw!r} must be yes/no")
            continue
        if len(scores) == len(WEIGHTS):
            rows.append({"candidate": candidate, "scores": scores, "veto": veto})
    if not rows and not errors:
        errors.append("input CSV has no data rows")
    return rows, errors


def decide(total: float, veto: bool) -> str:
    if veto:
        return "暂缓（存在一票否决项，先消除否决项）"
    if total >= 4.0:
        return "建议小范围试卖"
    if total >= 3.0:
        return "修改证据或方案后再测"
    return "暂缓"


def main(argv=None) -> int:
    args = parse_args(argv)
    rows, errors = load_rows(Path(args.input))
    if errors:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        return 2

    scored = []
    for row in rows:
        total = round(sum(row["scores"][k] * w for k, w in WEIGHTS.items()), 2)
        scored.append({
            "candidate": row["candidate"],
            "scores": {k: row["scores"][k] for k in WEIGHTS},
            "veto": row["veto"],
            "total": total,
            "decision": decide(total, row["veto"]),
        })
    scored.sort(key=lambda item: item["total"], reverse=True)
    result = {"weights": WEIGHTS, "candidates": scored}

    if args.output:
        output_path = Path(args.output)
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        except OSError as exc:
            print(f"error: cannot write output: {exc}", file=sys.stderr)
            return 1
        # Output verification: file must exist, be non-empty, and re-parse.
        try:
            verified = json.loads(output_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"error: output verification failed: {exc}", file=sys.stderr)
            return 1
        if verified != result or output_path.stat().st_size == 0:
            print("error: output verification failed: content mismatch", file=sys.stderr)
            return 1
        print(f"wrote {len(scored)} candidate(s) to {output_path}")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
