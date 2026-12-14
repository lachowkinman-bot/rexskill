#!/usr/bin/env python3
"""Generate onboarding training-plan deliverables from a validated schedule.

Usage:
    python scripts/executor.py --input evals/fixtures/sample_onboarding.csv \
        --output-dir out --formats xlsx,docx --title "新员工入职培训计划"

Formats: xlsx (openpyxl), docx (python-docx), md (stdlib markdown fallback).
Every output is re-read and verified before success is reported.
Exit codes: 0 = success, 3 = input invalid, 4 = generation/verification failed.
All locations come from arguments; no absolute paths are hardcoded.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from config import (DEFAULT_TITLE, EXIT_INPUT_ERROR, EXIT_OK, EXIT_OUTPUT_ERROR,
                    OPTIONAL_FIELDS, REQUIRED_FIELDS)
from validator import InputError, load_rows, validate_rows

SUPPORTED = ("xlsx", "docx", "md")


class OutputError(RuntimeError):
    """Raised when generation or output verification fails."""


def _cell(value) -> str:
    return "" if value is None else str(value).strip()


def write_xlsx(rows: list[dict], out_path: Path) -> None:
    try:
        from openpyxl import Workbook
    except ImportError as exc:
        raise OutputError("xlsx output needs openpyxl installed (pip install openpyxl)") from exc
    wb = Workbook()
    ws = wb.active
    ws.title = "培训计划"
    header = REQUIRED_FIELDS + OPTIONAL_FIELDS
    ws.append(header)
    for row in rows:
        ws.append([_cell(row.get(f)) for f in header])

    ws2 = wb.create_sheet("考核签核")
    ws2.append(["day", "module", "topic", "assessment", "sign_off", "结果"])
    for row in rows:
        ws2.append([_cell(row.get("day")), _cell(row.get("module")), _cell(row.get("topic")),
                    _cell(row.get("assessment")), _cell(row.get("sign_off")), "待评"])

    ws3 = wb.create_sheet("跟踪表")
    ws3.append(["day", "module", "topic", "计划时长(h)", "实际时长(h)", "完成情况"])
    for row in rows:
        ws3.append([_cell(row.get("day")), _cell(row.get("module")), _cell(row.get("topic")),
                    _cell(row.get("duration_hours")), "", "未开始"])
    wb.save(out_path)

    # Verify by re-reading the workbook we just wrote.
    from openpyxl import load_workbook
    check = load_workbook(out_path, read_only=True)
    try:
        if check.sheetnames != ["培训计划", "考核签核", "跟踪表"]:
            raise OutputError(f"xlsx sheet mismatch: {check.sheetnames}")
        if check["培训计划"].max_row != len(rows) + 1:
            raise OutputError("xlsx row count mismatch after write")
    finally:
        check.close()


def write_docx(rows: list[dict], out_path: Path, title: str, source_name: str) -> None:
    try:
        from docx import Document
    except ImportError as exc:
        raise OutputError("docx output needs python-docx installed (pip install python-docx)") from exc
    doc = Document()
    doc.add_heading(title, level=0)
    doc.add_paragraph(f"输入来源: {source_name}（共 {len(rows)} 行）。未在输入中提供的人名、")
    doc.add_paragraph("门店信息与考核标准不编造，须由门店按自身 SOP 确认后补充。")
    doc.add_heading("培训日程", level=1)
    table = doc.add_table(rows=1, cols=len(REQUIRED_FIELDS))
    for idx, field in enumerate(REQUIRED_FIELDS):
        table.rows[0].cells[idx].text = field
    for row in rows:
        cells = table.add_row().cells
        for idx, field in enumerate(REQUIRED_FIELDS):
            cells[idx].text = _cell(row.get(field))
    doc.add_heading("考核与独立上岗门槛", level=1)
    doc.add_paragraph("每一模块须按其 assessment 列完成考核并由带教角色签核后，方可进入下一模块；")
    doc.add_paragraph("不得以出勤代替考核，门槛数值由门店确认。")
    doc.add_heading("跟踪复盘", level=1)
    for item in ("记录每模块实际时长与完成情况（见 Excel 跟踪表）",
                 "复盘未达标模块并安排补训",
                 "独立上岗前由带教负责人签核确认"):
        doc.add_paragraph(item, style="List Bullet")
    doc.save(out_path)

    reopened = Document(str(out_path))
    if len(reopened.tables) < 1 or len(reopened.tables[0].rows) != len(rows) + 1:
        raise OutputError("docx table row count mismatch after write")


def write_md(rows: list[dict], out_path: Path, title: str, source_name: str) -> None:
    lines = [f"# {title}", "", f"输入来源: {source_name}（共 {len(rows)} 行）。", "",
             "| " + " | ".join(REQUIRED_FIELDS) + " |",
             "|" + "---|" * len(REQUIRED_FIELDS)]
    for row in rows:
        lines.append("| " + " | ".join(_cell(row.get(f)) for f in REQUIRED_FIELDS) + " |")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if title not in out_path.read_text(encoding="utf-8"):
        raise OutputError("md output verification failed (title missing)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate training-plan deliverables from a validated schedule.")
    parser.add_argument("--input", required=True, help="path to a .csv or .json training schedule")
    parser.add_argument("--output-dir", required=True, help="directory to write outputs into (created if missing)")
    parser.add_argument("--formats", default="xlsx,docx", help="comma-separated subset of: " + ",".join(SUPPORTED))
    parser.add_argument("--title", default=DEFAULT_TITLE, help="document title (default: %(default)s)")
    args = parser.parse_args(argv)

    formats = [f.strip().lower() for f in args.formats.split(",") if f.strip()]
    unknown = [f for f in formats if f not in SUPPORTED]
    if not formats or unknown:
        print(f"ERROR: --formats must be a non-empty subset of {SUPPORTED}, got {args.formats!r} "
              f"(unknown: {unknown})", file=sys.stderr)
        return EXIT_INPUT_ERROR

    try:
        rows = load_rows(Path(args.input))
    except InputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_INPUT_ERROR
    problems = validate_rows(rows, REQUIRED_FIELDS)
    if problems:
        for problem in problems:
            print(f"ERROR: {problem}", file=sys.stderr)
        return EXIT_INPUT_ERROR

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    outputs: list[str] = []
    try:
        for fmt in formats:
            out_path = out_dir / f"training-plan.{fmt}"
            if fmt == "xlsx":
                write_xlsx(rows, out_path)
            elif fmt == "docx":
                write_docx(rows, out_path, args.title, Path(args.input).name)
            else:
                write_md(rows, out_path, args.title, Path(args.input).name)
            if not out_path.is_file() or out_path.stat().st_size == 0:
                raise OutputError(f"output missing or empty: {out_path.as_posix()}")
            outputs.append(out_path.as_posix())
    except OutputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_OUTPUT_ERROR
    except OSError as exc:
        print(f"ERROR: cannot write output ({exc})", file=sys.stderr)
        return EXIT_OUTPUT_ERROR

    print(json.dumps({"passed": True, "rows": len(rows), "formats": formats,
                      "outputs": outputs}, ensure_ascii=False))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
