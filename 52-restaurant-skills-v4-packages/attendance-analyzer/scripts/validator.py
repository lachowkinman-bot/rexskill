#!/usr/bin/env python3
"""Completeness gate for attendance CSV exports.

Reuses the column mapping and parsing in analyze_attendance.py so both
scripts apply identical rules. Prints a JSON verdict.

Exit codes:
  0  input passes (required columns present, completeness >= threshold)
  1  completeness below --min-completeness
  2  input error (missing/unreadable file, missing columns, empty file,
     unparseable date/number)

Usage:
  python scripts/validator.py --input attendance.csv [--min-completeness 95]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from analyze_attendance import InputError, load_rows, completeness, REQUIRED_FIELDS  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", required=True, help="attendance CSV path")
    parser.add_argument(
        "--min-completeness",
        type=float,
        default=95.0,
        help="minimum completeness %% for required fields (default 95)",
    )
    args = parser.parse_args(argv)
    if not (0.0 <= args.min_completeness <= 100.0):
        parser.error("--min-completeness must be between 0 and 100")

    try:
        rows, present = load_rows(Path(args.input))
    except InputError as exc:
        print(json.dumps({"passed": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        print(f"error: {exc}", file=sys.stderr)
        return 2

    score = completeness(rows, present)
    passed = score >= args.min_completeness
    verdict = {
        "passed": passed,
        "records": len(rows),
        "fields_present": sorted(present),
        "required_fields": list(REQUIRED_FIELDS),
        "completeness_pct": score,
        "min_completeness_pct": args.min_completeness,
    }
    print(json.dumps(verdict, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
