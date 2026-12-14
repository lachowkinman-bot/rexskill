#!/usr/bin/env python3
"""Compute customer-audience overlap between two brands' ID lists.

Deterministic, standard-library-only helper for the
collaboration-audience-analyzer skill. It reads two lists of customer
identifiers (the same identifier column in each file, over the same time
window), de-duplicates within each list, and reports how many people are
unique to one side or shared by both.

Exit codes:
    0  success; result written to --output or printed to stdout
    2  input error (missing file, missing ID column, unsupported format,
       empty/invalid data); message printed to stderr, nothing written

Usage:
    python scripts/audience_overlap.py \
        --brand-a evals/fixtures/brand_a.csv \
        --brand-b evals/fixtures/brand_b.csv \
        --id-column customer_id \
        --output overlap_result.json
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

EXIT_OK = 0
EXIT_INPUT_ERROR = 2

SUPPORTED_SUFFIXES = {".csv", ".tsv", ".json", ".txt"}


class InputError(Exception):
    """Raised for any user-fixable input problem."""


def _clean_id(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _read_delimited(path: Path, id_column: str, label: str) -> tuple[list[str], str]:
    delimiter = "\t" if path.suffix == ".tsv" else ","
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, delimiter=delimiter)
            if reader.fieldnames is None:
                raise InputError(f"{label}: file is empty or has no header row: {path}")
            fields = [name.strip() if name else name for name in reader.fieldnames]
            if id_column not in fields:
                raise InputError(
                    f"{label}: ID column '{id_column}' not found in {path}; "
                    f"available columns: {reader.fieldnames}"
                )
            raw = []
            for row in reader:
                # Header names were matched after stripping; fall back to the
                # original header key if a header contained stray spaces.
                value = row.get(id_column)
                if value is None:
                    for key, val in row.items():
                        if key is not None and key.strip() == id_column:
                            value = val
                            break
                raw.append(_clean_id(value))
            return raw, f"delimited header={reader.fieldnames}"
    except OSError as exc:
        raise InputError(f"{label}: cannot read file {path}: {exc}") from exc
    except csv.Error as exc:
        raise InputError(f"{label}: cannot parse {path}: {exc}") from exc


def _read_json(path: Path, id_column: str, label: str) -> tuple[list[str], str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise InputError(f"{label}: cannot read file {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise InputError(f"{label}: invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, list):
        raise InputError(f"{label}: JSON input must be a list (of IDs or objects): {path}")
    raw: list[str] = []
    for index, item in enumerate(data):
        if isinstance(item, dict):
            if id_column not in item:
                raise InputError(
                    f"{label}: item {index} has no '{id_column}' key; "
                    f"keys present: {sorted(item.keys())}"
                )
            raw.append(_clean_id(item[id_column]))
        else:
            raw.append(_clean_id(item))
    return raw, "json list"


def _read_txt(path: Path, label: str) -> tuple[list[str], str]:
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError as exc:
        raise InputError(f"{label}: cannot read file {path}: {exc}") from exc
    return [_clean_id(line) for line in lines], "txt lines"


def read_ids(path_str: str, id_column: str, label: str) -> tuple[set[str], dict]:
    """Read one ID list; return (unique non-empty IDs, raw-file statistics)."""
    path = Path(path_str)
    if not path.is_file():
        raise InputError(f"{label}: file not found: {path_str}")
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise InputError(
            f"{label}: unsupported format '{suffix}' for {path_str}; "
            f"supported: {sorted(SUPPORTED_SUFFIXES)} "
            "(convert spreadsheets to CSV first)"
        )
    if suffix in (".csv", ".tsv"):
        raw, source = _read_delimited(path, id_column, label)
    elif suffix == ".json":
        raw, source = _read_json(path, id_column, label)
    else:
        raw, source = _read_txt(path, label)

    unique: set[str] = set()
    empty = 0
    duplicates = 0
    for value in raw:
        if not value:
            empty += 1
        elif value in unique:
            duplicates += 1
        else:
            unique.add(value)
    stats = {
        "file": path_str,
        "format": source,
        "total_rows": len(raw),
        "unique_ids": len(unique),
        "duplicate_rows": duplicates,
        "empty_id_rows": empty,
    }
    return unique, stats


def _ratio(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 4) if denominator else 0.0


def compute_overlap(ids_a: set[str], ids_b: set[str], id_column: str,
                    stats_a: dict, stats_b: dict) -> dict:
    intersection = ids_a & ids_b
    union = ids_a | ids_b
    only_a = ids_a - ids_b
    only_b = ids_b - ids_a
    smaller = min(len(ids_a), len(ids_b))
    return {
        "id_column": id_column,
        "brand_a": stats_a,
        "brand_b": stats_b,
        "result": {
            "unique_a": len(ids_a),
            "unique_b": len(ids_b),
            "intersection": len(intersection),
            "union": len(union),
            "only_a": len(only_a),
            "only_b": len(only_b),
            # Jaccard: shared people as a share of everyone either brand reaches.
            "jaccard": _ratio(len(intersection), len(union)),
            # Overlap coefficient: shared people as a share of the smaller list.
            "overlap_coefficient": _ratio(len(intersection), smaller),
            "share_of_a_shared": _ratio(len(intersection), len(ids_a)),
            "share_of_b_shared": _ratio(len(intersection), len(ids_b)),
            # People a joint campaign adds beyond the larger single list.
            "incremental_reach_vs_larger": len(union) - max(len(ids_a), len(ids_b)),
        },
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Compute customer-audience overlap between two ID lists."
    )
    parser.add_argument("--brand-a", required=True,
                        help="Path to brand A's ID file (.csv/.tsv/.json/.txt)")
    parser.add_argument("--brand-b", required=True,
                        help="Path to brand B's ID file (.csv/.tsv/.json/.txt)")
    parser.add_argument("--id-column", default="customer_id",
                        help="Identifier column present in both files (default: customer_id)")
    parser.add_argument("--output", default=None,
                        help="Write JSON result to this path (default: print to stdout)")
    args = parser.parse_args(argv)

    try:
        ids_a, stats_a = read_ids(args.brand_a, args.id_column, "brand A")
        ids_b, stats_b = read_ids(args.brand_b, args.id_column, "brand B")
        if not ids_a:
            raise InputError("brand A contains no valid (non-empty, unique) IDs")
        if not ids_b:
            raise InputError("brand B contains no valid (non-empty, unique) IDs")

        result = compute_overlap(ids_a, ids_b, args.id_column, stats_a, stats_b)
        text = json.dumps(result, ensure_ascii=False, indent=2)

        if args.output:
            out_path = Path(args.output)
            try:
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(text + "\n", encoding="utf-8")
            except OSError as exc:
                raise InputError(f"cannot write output {args.output}: {exc}") from exc
            # Output validation: re-read and confirm the structure written.
            try:
                check = json.loads(out_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                print(f"error: output validation failed for {args.output}: {exc}",
                      file=sys.stderr)
                return EXIT_INPUT_ERROR
            if check.get("result", {}).get("union") != result["result"]["union"]:
                print(f"error: output validation mismatch in {args.output}", file=sys.stderr)
                return EXIT_INPUT_ERROR
            print(f"Wrote {args.output}: union={result['result']['union']}, "
                  f"intersection={result['result']['intersection']}, "
                  f"jaccard={result['result']['jaccard']}, "
                  f"overlap_coefficient={result['result']['overlap_coefficient']}")
        else:
            print(text)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_INPUT_ERROR
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
