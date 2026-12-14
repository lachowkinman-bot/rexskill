#!/usr/bin/env python3
"""Validate a generated emergency plan (and optionally its action checklist).

Exit codes:
  0  all required headings (and checklist columns, if given) are present
  1  validation failed (missing heading/column or unresolved placeholder)
  2  input error (missing --plan file or unreadable checklist)
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

REQUIRED_HEADINGS = ["## 场景与严重程度", "## 岗位与替补", "## 升级阈值", "## 通讯与离线联系", "## 复盘"]
REQUIRED_CHECKLIST_COLUMNS = ["触发条件", "行动", "负责人角色", "替补角色", "时限", "状态"]
UNRESOLVED_TOKENS = ["[待填写]", "[输入]", "XX%", "TODO", "Lorem ipsum"]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, help="emergency_plan.md produced by scripts/executor.py")
    parser.add_argument("--checklist", help="optional action_checklist.csv to validate alongside the plan")
    args = parser.parse_args(argv)

    plan_path = Path(args.plan)
    if not plan_path.is_file():
        print(f"error: plan file not found: {plan_path.as_posix()}", file=sys.stderr)
        return 2
    try:
        text = plan_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: cannot read plan file: {exc}", file=sys.stderr)
        return 2

    failures = []
    passes = 0
    for heading in REQUIRED_HEADINGS:
        if heading in text:
            passes += 1
            print(f"PASS heading {heading}")
        else:
            failures.append(f"missing heading {heading!r}")
            print(f"FAIL heading {heading}")
    for token in UNRESOLVED_TOKENS:
        if token in text:
            failures.append(f"unresolved placeholder {token!r} still present")
            print(f"FAIL unresolved placeholder {token!r}")
    if "待确认" in text:
        print("WARN plan still contains '待确认' items; fill substitutes/contacts before treating it as executable")

    if args.checklist:
        checklist_path = Path(args.checklist)
        if not checklist_path.is_file():
            print(f"error: checklist file not found: {checklist_path.as_posix()}", file=sys.stderr)
            return 2
        try:
            with checklist_path.open(newline="", encoding="utf-8-sig") as handle:
                reader = csv.DictReader(handle)
                columns = reader.fieldnames or []
                missing = [c for c in REQUIRED_CHECKLIST_COLUMNS if c not in columns]
                if missing:
                    failures.append(f"checklist missing column(s): {', '.join(missing)}")
                    print(f"FAIL checklist columns {columns}")
                else:
                    rows = list(reader)
                    if not rows:
                        failures.append("checklist has no data rows")
                        print("FAIL checklist is empty")
                    else:
                        passes += 1
                        print(f"PASS checklist columns and {len(rows)} row(s)")
        except (OSError, UnicodeDecodeError) as exc:
            print(f"error: cannot read checklist file: {exc}", file=sys.stderr)
            return 2

    if failures:
        print(f"validation failed: {len(failures)} problem(s), {passes} check(s) passed")
        return 1
    print(f"validation passed: {passes} check(s) passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
