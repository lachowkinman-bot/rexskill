#!/usr/bin/env python3
"""Validate a training-plan input file (CSV or JSON) using only the stdlib.

Usage:
    python scripts/validator.py --input evals/fixtures/sample_onboarding.csv
    python scripts/validator.py --input schedule.json

Exit codes: 0 = valid, 3 = input missing/invalid (details on stderr).
Required fields per row: day, module, topic, trainer_role,
duration_hours, assessment (overridable with --required-fields).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from config import EXIT_INPUT_ERROR, EXIT_OK, REQUIRED_FIELDS


class InputError(ValueError):
    """Raised for any user-fixable input problem."""


def load_rows(path: Path) -> list[dict]:
    """Load rows from a .csv, .json (object array or {"rows": [...]}) file."""
    if not path.is_file():
        raise InputError(f"input file not found: {path.as_posix()} (pass --input with a real path)")
    suffix = path.suffix.lower()
    try:
        if suffix == ".csv":
            with path.open(encoding="utf-8-sig", newline="") as fh:
                reader = csv.DictReader(fh)
                if reader.fieldnames is None:
                    raise InputError(f"{path.as_posix()}: empty CSV (no header row)")
                rows = [{(k or "").strip(): (v.strip() if isinstance(v, str) else v)
                         for k, v in row.items() if k is not None}
                        for row in reader]
        elif suffix == ".json":
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("rows"), list):
                data = data["rows"]
            if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
                raise InputError(f"{path.as_posix()}: JSON must be an array of objects or {{\"rows\": [...]}}")
            rows = [{str(k): v for k, v in r.items()} for r in data]
        else:
            raise InputError(f"{path.as_posix()}: unsupported format '{suffix}' (use .csv or .json)")
    except json.JSONDecodeError as exc:
        raise InputError(f"{path.as_posix()}: invalid JSON ({exc})") from exc
    except OSError as exc:
        raise InputError(f"{path.as_posix()}: cannot read file ({exc})") from exc
    if not rows:
        raise InputError(f"{path.as_posix()}: no data rows found")
    return rows


def validate_rows(rows: list[dict], required_fields: list[str]) -> list[str]:
    """Return a list of human-readable problems; empty list means valid."""
    problems: list[str] = []
    present = set()
    for row in rows:
        present.update(row.keys())
    missing = [f for f in required_fields if f not in present]
    if missing:
        problems.append(f"missing required field(s): {', '.join(missing)}")
        return problems  # per-row checks are meaningless without the columns

    seen: set[tuple] = set()
    for idx, row in enumerate(rows, start=2):  # line 1 is the CSV header / first JSON row
        label = f"row {idx}"
        for field in required_fields:
            value = row.get(field)
            if value is None or (isinstance(value, str) and not value.strip()):
                problems.append(f"{label}: field '{field}' is empty")
        day_raw, dur_raw = row.get("day"), row.get("duration_hours")
        try:
            if int(str(day_raw).strip()) < 1:
                raise ValueError
        except (TypeError, ValueError):
            problems.append(f"{label}: 'day' must be a positive integer, got {day_raw!r}")
        try:
            if float(str(dur_raw).strip()) <= 0:
                raise ValueError
        except (TypeError, ValueError):
            problems.append(f"{label}: 'duration_hours' must be a positive number, got {dur_raw!r}")
        key = (str(row.get("day", "")).strip(), str(row.get("module", "")).strip(),
               str(row.get("topic", "")).strip())
        if key in seen:
            problems.append(f"{label}: duplicate (day, module, topic) = {key}")
        seen.add(key)
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a training-plan input CSV/JSON file.")
    parser.add_argument("--input", required=True, help="path to a .csv or .json training schedule")
    parser.add_argument("--required-fields", default="",
                        help="comma-separated override for required fields (default: " + ",".join(REQUIRED_FIELDS) + ")")
    args = parser.parse_args(argv)

    required = [f.strip() for f in args.required_fields.split(",") if f.strip()] or list(REQUIRED_FIELDS)
    try:
        rows = load_rows(Path(args.input))
    except InputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_INPUT_ERROR

    problems = validate_rows(rows, required)
    if problems:
        for problem in problems:
            print(f"ERROR: {problem}", file=sys.stderr)
        return EXIT_INPUT_ERROR

    print(json.dumps({
        "passed": True,
        "input": Path(args.input).as_posix(),
        "rows": len(rows),
        "required_fields": required,
        "fields": sorted({k for row in rows for k in row}),
    }, ensure_ascii=False))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
