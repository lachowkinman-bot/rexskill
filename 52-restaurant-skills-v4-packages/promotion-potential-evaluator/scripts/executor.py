#!/usr/bin/env python3
"""Score promotion candidates deterministically (standard library only).

Usage:
    python scripts/executor.py --input evals/fixtures/candidates.csv --output out.json
    python scripts/executor.py --input evals/fixtures/candidates.csv --output out.json --weights weights.json

The output JSON is written and then re-read and checked before success is
reported. Exit codes: 0 = scored and verified, 2 = data validation failed
(no conclusion produced), 3 = usage / IO / weights / output-verify failure.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    CONDITIONAL_TOTAL,
    DEFAULT_WEIGHTS,
    DIMENSION_LABELS,
    DIMENSIONS,
    INTEGRITY_GATE,
    MIN_DIMENSION_FOR_READY,
    MIN_EVIDENCE_MONTHS,
    READY_TOTAL,
    REQUIRED_COLUMNS,
    SCORE_MAX,
)
from validator import InputError, validate_rows


class ValidationFailed(Exception):
    def __init__(self, summary):
        super().__init__("validation failed")
        self.summary = summary


def load_rows(path):
    """Load a CSV or JSON candidate table. Returns (fieldnames, rows)."""
    p = Path(path)
    if not p.is_file():
        raise InputError(f"input file not found: {path}")
    suffix = p.suffix.lower()
    try:
        if suffix == ".csv":
            with p.open("r", encoding="utf-8-sig", newline="") as fh:
                reader = csv.DictReader(fh)
                if not reader.fieldnames:
                    raise InputError("input CSV has no header row")
                rows = [r for r in reader if any((v or "").strip() for v in r.values())]
                fieldnames = list(reader.fieldnames)
        elif suffix == ".json":
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data = data.get("candidates", [])
            if not isinstance(data, list) or not data:
                raise InputError("JSON input must be a non-empty list of candidate objects")
            rows = [{k: ("" if v is None else str(v)) for k, v in row.items()} for row in data]
            fieldnames = sorted({k for row in rows for k in row})
            # Preserve the canonical column order for reporting.
            fieldnames = [c for c in REQUIRED_COLUMNS if c in fieldnames] + [c for c in fieldnames if c not in REQUIRED_COLUMNS]
        else:
            raise InputError(f"unsupported input type {suffix!r}; use .csv or .json")
    except InputError:
        raise
    except (OSError, json.JSONDecodeError, AttributeError) as exc:
        raise InputError(f"cannot parse input file: {exc}") from exc
    if not rows:
        raise InputError("input contains no candidate rows")
    return fieldnames, rows


def load_weights(path):
    """Load and check a weights JSON file ({dimension: weight}); sums to 1."""
    if not path:
        return dict(DEFAULT_WEIGHTS)
    p = Path(path)
    if not p.is_file():
        raise InputError(f"weights file not found: {path}")
    try:
        weights = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InputError(f"cannot parse weights file: {exc}") from exc
    if not isinstance(weights, dict) or set(weights) != set(DIMENSIONS):
        raise InputError(f"weights must contain exactly the dimensions: {DIMENSIONS}")
    try:
        weights = {k: float(v) for k, v in weights.items()}
    except (TypeError, ValueError) as exc:
        raise InputError(f"weights must be numeric: {exc}") from exc
    if any(v < 0 for v in weights.values()) or abs(sum(weights.values()) - 1.0) > 1e-9:
        raise InputError("weights must be non-negative and sum to 1.0")
    return weights


def score_candidate(row, weights):
    scores = {dim: float(row[dim]) for dim in DIMENSIONS}
    total_100 = round(sum(scores[d] * weights[d] for d in DIMENSIONS) / SCORE_MAX * 100, 1)
    months = float(row.get("evidence_months") or 0)
    lowest = sorted(DIMENSIONS, key=lambda d: scores[d])[:2]
    gaps = [d for d in DIMENSIONS if scores[d] < MIN_DIMENSION_FOR_READY]

    if scores["integrity"] < INTEGRITY_GATE:
        recommendation = "暂缓晋升（品行门槛未通过）"
    elif total_100 >= READY_TOTAL and not gaps and months >= MIN_EVIDENCE_MONTHS:
        recommendation = "建议晋升"
    elif total_100 >= CONDITIONAL_TOTAL:
        recommendation = "有条件晋升（培养后复评）"
    else:
        recommendation = "暂不建议晋升"

    return {
        "candidate_id": row["candidate_id"],
        "target_role": row.get("target_role", ""),
        "evidence_months": months,
        "scores": scores,
        "labels": {d: DIMENSION_LABELS[d] for d in DIMENSIONS},
        "weighted_total_100": total_100,
        "lowest_dimensions": [{"dimension": d, "label": DIMENSION_LABELS[d], "score": scores[d]} for d in lowest],
        "below_minimum_dimensions": [DIMENSION_LABELS[d] for d in gaps],
        "recommendation": recommendation,
    }


def run(input_path, output_path, weights=None):
    weights = weights or dict(DEFAULT_WEIGHTS)
    fieldnames, rows = load_rows(input_path)
    summary = validate_rows(fieldnames, rows)
    if not summary["passed"]:
        raise ValidationFailed(summary)
    candidates = [score_candidate(row, weights) for row in rows]
    result = {
        "skill_name": "promotion-potential-evaluator",
        "input": str(input_path),
        "weights": weights,
        "validation": summary,
        "candidates": candidates,
        "summary": {
            "candidate_count": len(candidates),
            "recommendations": {c["recommendation"]: sum(1 for x in candidates if x["recommendation"] == c["recommendation"]) for c in candidates},
        },
    }
    out = Path(output_path)
    try:
        if out.parent and str(out.parent) not in ("", "."):
            out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        raise InputError(f"cannot write output file: {exc}") from exc
    # Verify the written file before reporting success.
    try:
        check = json.loads(out.read_text(encoding="utf-8"))
        verified = out.is_file() and out.stat().st_size > 0 and len(check.get("candidates", [])) == len(candidates)
    except (OSError, json.JSONDecodeError):
        verified = False
    if not verified:
        raise InputError("output verification failed: written file could not be re-read as expected")
    return result


class SkillExecutor:
    """Class-style entry point kept for callers of the previous API."""

    def __init__(self, skill_name="promotion-potential-evaluator", weights=None):
        self.skill_name = skill_name
        self.weights = weights or dict(DEFAULT_WEIGHTS)

    def run(self, input_path, output_path):
        return run(input_path, output_path, self.weights)


def create_executor(skill_name="promotion-potential-evaluator", config=None):
    weights = (config or {}).get("weights")
    return SkillExecutor(skill_name, weights)


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"error: {message}", file=sys.stderr)
        raise SystemExit(3)


def main(argv=None):
    parser = ArgumentParser(description="Score promotion candidates from a CSV/JSON table.")
    parser.add_argument("--input", required=True, help="candidate table (.csv or .json), forward-slash path")
    parser.add_argument("--output", required=True, help="result JSON path to write, forward-slash path")
    parser.add_argument("--weights", help="optional weights JSON {dimension: weight}, must sum to 1.0")
    args = parser.parse_args(argv)
    try:
        result = run(args.input, args.output, load_weights(args.weights))
    except ValidationFailed as exc:
        print(json.dumps({"passed": False, "error": "data validation failed; no conclusion produced", "validation": exc.summary}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2
    except InputError as exc:
        print(json.dumps({"passed": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 3
    print(json.dumps({"passed": True, "output": args.output, "candidate_count": result["summary"]["candidate_count"], "recommendations": result["summary"]["recommendations"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
