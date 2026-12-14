#!/usr/bin/env python3
"""Validate restaurant SOP compliance check records (CSV).

Required columns (canonical names; common Chinese aliases are accepted):
    store_id, check_date, sop_item, checked, compliant

Exit codes:
    0  validation passed
    1  validation failed (row errors, or completeness below threshold)
    2  input/usage error (missing file, unreadable CSV, missing columns,
       empty file, unwritable output)
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

REQUIRED_COLUMNS = ["store_id", "check_date", "sop_item", "checked", "compliant"]
OPTIONAL_COLUMNS = ["category", "auditor", "notes"]

ALIASES = {
    "store_id": {"store_id", "store", "门店", "门店id", "门店编号", "门店编码", "店铺"},
    "check_date": {"check_date", "date", "检查日期", "日期"},
    "sop_item": {"sop_item", "item", "检查项", "sop检查项", "标准项", "检查项目"},
    "checked": {"checked", "total_checked", "检查数", "检查次数", "抽查数"},
    "compliant": {"compliant", "compliant_count", "达标数", "合格数", "通过数"},
    "category": {"category", "类别", "分类"},
    "auditor": {"auditor", "检查人", "审核人"},
    "notes": {"notes", "备注", "说明"},
}
_HEADER_TO_CANONICAL = {
    alias: canonical
    for canonical, aliases in ALIASES.items()
    for alias in aliases
}
_DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d")


def _normalize_header(name: str) -> str:
    return name.strip().lower().replace(" ", "").replace("　", "")


class InputError(Exception):
    """Fatal input problem; maps to exit code 2."""


def load_rows(path: str | Path) -> tuple[list[dict[str, str]], list[str]]:
    """Load a CSV and return (rows with canonical keys, canonical fields).

    Raises InputError for a missing/unreadable file, missing required
    columns, or a file with no data rows.
    """
    csv_path = Path(path)
    if not csv_path.is_file():
        raise InputError(f"input file not found: {csv_path}")
    try:
        with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise InputError(f"input file has no header row: {csv_path}")
            canon_of = {}
            for raw_name in reader.fieldnames:
                canonical = _HEADER_TO_CANONICAL.get(_normalize_header(raw_name or ""))
                if canonical and canonical not in canon_of:
                    canon_of[canonical] = raw_name
            missing = [c for c in REQUIRED_COLUMNS if c not in canon_of]
            if missing:
                raise InputError(
                    "missing required column(s): " + ", ".join(missing)
                    + f" (required: {', '.join(REQUIRED_COLUMNS)})"
                )
            fields = [c for c in REQUIRED_COLUMNS + OPTIONAL_COLUMNS if c in canon_of]
            rows: list[dict[str, str]] = []
            for raw in reader:
                if raw is None or all(
                    (raw.get(canon_of[c]) or "").strip() == "" for c in REQUIRED_COLUMNS
                ):
                    continue  # skip fully blank lines
                rows.append(
                    {c: (raw.get(canon_of[c]) or "").strip() for c in fields}
                )
    except InputError:
        raise
    except OSError as exc:
        raise InputError(f"cannot read input file {csv_path}: {exc}") from exc
    except csv.Error as exc:
        raise InputError(f"cannot parse CSV {csv_path}: {exc}") from exc
    if not rows:
        raise InputError(f"input file contains no data rows: {csv_path}")
    return rows, fields


def _parse_int(value: str) -> int | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() else None


def _is_valid_date(value: str) -> bool:
    for fmt in _DATE_FORMATS:
        try:
            datetime.strptime(value, fmt)
            return True
        except ValueError:
            continue
    return False


def validate_rows(
    rows: list[dict[str, str]],
    completeness_threshold: float = 95.0,
    min_rows: int = 1,
) -> dict:
    """Validate loaded rows. Returns a JSON-serialisable result dict."""
    errors: list[dict] = []
    warnings: list[dict] = []

    def err(row_no: int, field: str, message: str) -> None:
        errors.append({"row": row_no, "field": field, "message": message})

    if len(rows) < min_rows:
        err(0, "rows", f"only {len(rows)} data row(s); need at least {min_rows}")

    keys: list[tuple[str, str, str]] = []
    filled = 0
    total_cells = 0
    for idx, row in enumerate(rows):
        row_no = idx + 2  # CSV line number (header is line 1)
        for col in REQUIRED_COLUMNS:
            total_cells += 1
            if row.get(col, "") != "":
                filled += 1
        store = row.get("store_id", "")
        item = row.get("sop_item", "")
        date = row.get("check_date", "")
        if not store:
            err(row_no, "store_id", "store_id is empty")
        if not item:
            err(row_no, "sop_item", "sop_item is empty")
        if not date:
            err(row_no, "check_date", "check_date is empty")
        elif not _is_valid_date(date):
            err(row_no, "check_date", f"check_date '{date}' is not YYYY-MM-DD")
        if store and item and date:
            keys.append((store, date, item))

        checked = _parse_int(row.get("checked", ""))
        compliant = _parse_int(row.get("compliant", ""))
        if row.get("checked", "") == "":
            err(row_no, "checked", "checked is empty")
        elif checked is None:
            err(row_no, "checked", f"checked '{row['checked']}' is not an integer")
        elif checked < 1:
            err(row_no, "checked", f"checked must be >= 1, got {checked}")
        if row.get("compliant", "") == "":
            err(row_no, "compliant", "compliant is empty")
        elif compliant is None:
            err(row_no, "compliant", f"compliant '{row['compliant']}' is not an integer")
        elif compliant < 0:
            err(row_no, "compliant", f"compliant must be >= 0, got {compliant}")
        if checked is not None and compliant is not None and compliant > checked:
            err(
                row_no,
                "compliant",
                f"compliant ({compliant}) exceeds checked ({checked})",
            )

    completeness = round(100.0 * filled / total_cells, 2) if total_cells else 0.0
    if completeness < completeness_threshold:
        err(
            0,
            "overall",
            f"completeness {completeness}% is below threshold {completeness_threshold}%",
        )

    for (store, date, item), count in sorted(Counter(keys).items()):
        if count > 1:
            warnings.append(
                {
                    "field": "duplicate_key",
                    "message": (
                        f"{count} rows share store_id={store}, "
                        f"check_date={date}, sop_item={item}; kept as separate "
                        "checks — confirm this is not a duplicated upload"
                    ),
                }
            )

    passed = not errors
    return {
        "passed": passed,
        "rows": len(rows),
        "completeness_pct": completeness,
        "completeness_threshold_pct": completeness_threshold,
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate SOP compliance check records (CSV)."
    )
    parser.add_argument("input", help="input CSV path")
    parser.add_argument("--output", help="optional path to write the JSON result")
    parser.add_argument(
        "--completeness-threshold",
        type=float,
        default=95.0,
        help="minimum required-field completeness %% (default: 95)",
    )
    parser.add_argument(
        "--min-rows", type=int, default=1, help="minimum data rows (default: 1)"
    )
    args = parser.parse_args(argv)

    try:
        rows, _fields = load_rows(args.input)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    result = validate_rows(rows, args.completeness_threshold, args.min_rows)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        try:
            Path(args.output).write_text(text + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot write output {args.output}: {exc}", file=sys.stderr)
            return 2
        if not Path(args.output).is_file() or Path(args.output).stat().st_size == 0:
            print(f"error: output verification failed: {args.output}", file=sys.stderr)
            return 2
    print(text)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
