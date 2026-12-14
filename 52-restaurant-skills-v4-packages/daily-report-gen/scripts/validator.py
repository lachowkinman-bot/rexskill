#!/usr/bin/env python3
"""Validate daily-report input data (CSV/JSON). Stdlib only.

Exit codes: 0 passed, 2 input error (missing file/format/columns),
1 other processing error. Result is printed as JSON to stdout.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # keep the shipped skill free of __pycache__
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from executor import REQUIRED, InputError, completeness, load_rows
except ImportError as exc:  # pragma: no cover
    print(json.dumps({"passed": False, "error": f"executor import failed: {exc}"},
                     ensure_ascii=False))
    sys.exit(1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="input .csv or .json data file")
    args = parser.parse_args(argv)
    try:
        rows, mapping = load_rows(Path(args.input))
    except InputError as exc:
        print(json.dumps({"passed": False, "missing_or_invalid": str(exc),
                          "required": REQUIRED}, ensure_ascii=False, indent=2))
        return 2
    score = completeness(rows)
    warnings = []
    if len(rows) < 7:
        warnings.append("数据不足 7 天，结论仅供参考")
    if score < 95:
        warnings.append(f"完整性 {score}% 低于 95% 阈值")
    result = {
        "passed": score >= 95,
        "rows": len(rows),
        "completeness_pct": score,
        "columns": mapping,
        "required": REQUIRED,
        "warnings": warnings,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 2


if __name__ == "__main__":
    sys.exit(main())
