#!/usr/bin/env python3
"""Desensitize a LOCAL copy of the user's own ledgers (never inside the repo).

Replaces entity/person names from a mapping file, masks long account
numbers (keeping the last four digits), shifts dates, and scales amounts
by one uniform factor using largest-remainder allocation per entry, so
debits still equal credits to the cent. The mapping file must
live OUTSIDE this skill and outside the repository tree, and the output
must also be written outside both; otherwise the script refuses (exit 2).

WARNING: pseudonymized data can still be personal data (GDPR, GLBA, PIPL).
A legal review is required before sharing or any use beyond local
processing. This script does not anonymize data by itself.

Mapping JSON shape (any subset):
  {"replacements": {"原名称": "替换名称"},
   "entities":     {"原企业名": "示例企业"},
   "persons":      {"原人名": "示例人员"},
   "account_masks": {"完整账号": "****后四位"}}
Exit codes: 0 success, 1 IO/parse error, 2 policy refusal.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_FLOOR, ROUND_HALF_UP
from pathlib import Path

CENT = Decimal("0.01")
DATE_HINTS = ("date", "日期", "发生", "凭证日期", "交易日期")
AMOUNT_HINTS = ("amount", "debit", "credit", "balance", "inflow", "outflow",
                "金额", "借方", "贷方", "余额", "收入", "支出")
ACCOUNT_HINTS = ("account", "账号", "账户", "卡号", "开户")
ACCOUNT_RE = re.compile(r"[0-9][0-9 \t-]{7,}[0-9]")

WARNING = (
    "WARNING: pseudonymized data can still be personal data "
    "(GDPR, GLBA, PIPL). A legal review is required before sharing or any "
    "use beyond local processing. LOCAL USE ONLY: this script runs on the "
    "user's own data; do not write inside a skill/repository tree."
)


def is_inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def parse_amount(raw):
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return Decimal(str(raw))
    s = str(raw).strip()
    if s in ("", "-"):
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace(",", "").replace("¥", "").replace("￥", "").replace(" ", "")
    try:
        v = Decimal(s)
    except InvalidOperation:
        return None
    return -v if neg else v


def shift_date_value(raw, days: int):
    if isinstance(raw, datetime):
        return (raw + timedelta(days=days)).date().isoformat() if raw.time() == datetime.min.time() else (raw + timedelta(days=days)).isoformat()
    if isinstance(raw, date):
        return (raw + timedelta(days=days)).isoformat()
    s = str(raw).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y%m%d"):
        try:
            return (datetime.strptime(s, fmt).date() + timedelta(days=days)).isoformat()
        except ValueError:
            continue
    return raw


def mask_accounts(text: str, masks: dict) -> str:
    if text in masks:
        return masks[text]
    def repl(m):
        digits = re.sub(r"\D", "", m.group(0))
        if len(digits) < 8:
            return m.group(0)
        exact = masks.get(m.group(0)) or masks.get(digits)
        return exact if exact else "****" + digits[-4:]
    return ACCOUNT_RE.sub(repl, text)


def transform_text(text, replacements, masks):
    out = str(text)
    for old, new in replacements:
        if old:
            out = out.replace(old, new)
    return mask_accounts(out, masks)


def q2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def find_col(headers, needles):
    for i, h in enumerate(headers):
        low = str(h).lower()
        if any(n.lower() in low for n in needles):
            return i
    return None


def allocate_scaled(values, scale):
    """Scale amounts so the group total is exact to the cent.

    Each value is floored to cents after scaling, then the cents needed to
    reach the scaled group total are given to the largest remainders. For a
    balanced entry both sides receive the same scaled total, so debits and
    credits remain equal even when scale creates half-cent fractions.
    """
    if not values:
        return []
    if any(v < 0 for v in values):
        return [q2(v * scale) for v in values]
    total_cents = int((sum(values, Decimal("0")) * scale * 100).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP))
    raw = [v * scale * 100 for v in values]
    floors = [int(r.to_integral_value(rounding=ROUND_FLOOR)) for r in raw]
    cents = floors[:]
    remainder = total_cents - sum(floors)
    order = sorted(range(len(values)), key=lambda i: (-(raw[i] - floors[i]), i))
    step = 0
    while remainder > 0:
        cents[order[step % len(order)]] += 1
        remainder -= 1
        step += 1
    step = 0
    while remainder < 0:
        cents[order[-(step % len(order)) - 1]] -= 1
        remainder += 1
        step += 1
    return [(Decimal(c) / Decimal(100)).quantize(CENT) for c in cents]


def process_csv(src: Path, dst: Path, replacements, masks, days, scale):
    with src.open(newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text("", encoding="utf-8")
        return 0
    headers = [str(h or "") for h in rows[0]]
    date_cols = {i for i, h in enumerate(headers) if any(k in h.lower() for k in DATE_HINTS)}
    amount_cols = {i for i, h in enumerate(headers) if any(k in h.lower() for k in AMOUNT_HINTS)}
    account_cols = {i for i, h in enumerate(headers) if any(k in h.lower() for k in ACCOUNT_HINTS)}
    debit_col = find_col(headers, ("debit", "借方"))
    credit_col = find_col(headers, ("credit", "贷方"))
    entry_col = find_col(headers, ("entry", "分录编号", "凭证号", "凭证编号"))
    inflow_col = find_col(headers, ("inflow", "收入金额"))
    outflow_col = find_col(headers, ("outflow", "支出金额"))
    balance_col = find_col(headers, ("balance", "余额"))

    out_rows = [headers]
    originals: list[dict] = []
    for row in rows[1:]:
        padded = list(row) + [""] * max(0, len(headers) - len(row))
        new, orig = [], {}
        for i, cell in enumerate(padded):
            if i in amount_cols:
                orig[i] = parse_amount(cell) if cell not in ("", None) else None
                new.append(cell)  # scaled in the second pass below
            elif i in date_cols and cell not in ("", None):
                try:
                    new.append(shift_date_value(cell, days))
                except Exception:  # noqa: BLE001 - keep original on odd formats
                    new.append(cell)
            else:
                v = transform_text("" if cell is None else str(cell), replacements, masks)
                new.append(mask_accounts(v, masks) if i in account_cols else v)
        originals.append(orig)
        out_rows.append(new)

    handled: set[int] = set()
    if debit_col is not None and credit_col is not None and debit_col in amount_cols and credit_col in amount_cols:
        groups: dict = {}
        for ridx in range(len(originals)):
            key = out_rows[ridx + 1][entry_col] if entry_col is not None else "all"
            groups.setdefault(key, []).append(ridx)
        for idxs in groups.values():
            for col in (debit_col, credit_col):
                present = [r for r in idxs if originals[r].get(col) is not None]
                for r, val in zip(present, allocate_scaled([originals[r][col] for r in present], scale)):
                    out_rows[r + 1][col] = str(val)
        handled.update({debit_col, credit_col})

    if None not in (inflow_col, outflow_col, balance_col):
        scaled_in = [q2((originals[r].get(inflow_col) or Decimal("0")) * scale) for r in range(len(originals))]
        scaled_out = [q2((originals[r].get(outflow_col) or Decimal("0")) * scale) for r in range(len(originals))]
        for r in range(len(originals)):
            if originals[r].get(inflow_col) is not None:
                out_rows[r + 1][inflow_col] = str(scaled_in[r])
            if originals[r].get(outflow_col) is not None:
                out_rows[r + 1][outflow_col] = str(scaled_out[r])
        first = next((r for r in range(len(originals)) if originals[r].get(balance_col) is not None), None)
        if first is not None:
            opening = (originals[first][balance_col]
                       - (originals[first].get(inflow_col) or Decimal("0"))
                       + (originals[first].get(outflow_col) or Decimal("0")))
            running = q2(opening * scale)
            for r in range(len(originals)):
                running += scaled_in[r] - scaled_out[r]
                if originals[r].get(balance_col) is not None:
                    out_rows[r + 1][balance_col] = str(q2(running))
        handled.update({inflow_col, outflow_col, balance_col})

    for ridx, orig in enumerate(originals):
        for col in amount_cols - handled:
            parsed = orig.get(col)
            if parsed is not None:
                out_rows[ridx + 1][col] = str(q2(parsed * scale))
            elif out_rows[ridx + 1][col] not in ("", None):
                out_rows[ridx + 1][col] = transform_text(str(out_rows[ridx + 1][col]), replacements, masks)

    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("w", newline="", encoding="utf-8-sig") as fh:
        csv.writer(fh).writerows(out_rows)
    return len(out_rows) - 1


def process_xlsx(src: Path, dst: Path, replacements, masks, days, scale):
    from openpyxl import load_workbook
    wb = load_workbook(src)
    count = 0
    for ws in wb.worksheets:
        headers = [str(c.value or "") for c in ws[1]]
        date_cols = {i + 1 for i, h in enumerate(headers) if any(k in h.lower() for k in DATE_HINTS)}
        amount_cols = {i + 1 for i, h in enumerate(headers) if any(k in h.lower() for k in AMOUNT_HINTS)}

        def col1(needles):
            idx = find_col(headers, needles)
            return idx + 1 if idx is not None else None

        debit_col, credit_col = col1(("debit", "借方")), col1(("credit", "贷方"))
        entry_col = col1(("entry", "分录编号", "凭证号", "凭证编号"))
        inflow_col = col1(("inflow", "收入金额"))
        outflow_col = col1(("outflow", "支出金额"))
        balance_col = col1(("balance", "余额"))
        data_rows = [row for row in ws.iter_rows(min_row=2)]
        entry_keys = []
        originals: list[dict] = []
        for row in data_rows:
            entry_keys.append(ws.cell(row=row[0].row, column=entry_col).value if entry_col and row else "all")
            originals.append({})
        for ridx, row in enumerate(data_rows):
            for cell in row:
                if cell.value is None:
                    continue
                count += 1
                if cell.column in date_cols and isinstance(cell.value, (date, datetime, str)):
                    cell.value = shift_date_value(cell.value, days)
                elif cell.column in amount_cols:
                    if isinstance(cell.value, (int, float)):
                        originals[ridx][cell.column] = Decimal(str(cell.value))
                    elif isinstance(cell.value, str):
                        parsed = parse_amount(cell.value)
                        if parsed is not None:
                            originals[ridx][cell.column] = parsed
                        else:
                            cell.value = transform_text(cell.value, replacements, masks)
                elif isinstance(cell.value, str):
                    cell.value = transform_text(cell.value, replacements, masks)
                elif isinstance(cell.value, (date, datetime)):
                    cell.value = shift_date_value(cell.value, days)

        def set_cell(ridx, col, value):
            ws.cell(row=data_rows[ridx][0].row, column=col).value = float(value)

        handled: set[int] = set()
        if debit_col and credit_col and debit_col in amount_cols and credit_col in amount_cols:
            groups: dict = {}
            for ridx, key in enumerate(entry_keys):
                groups.setdefault(key, []).append(ridx)
            for idxs in groups.values():
                for col in (debit_col, credit_col):
                    present = [r for r in idxs if originals[r].get(col) is not None]
                    for r, val in zip(present, allocate_scaled([originals[r][col] for r in present], scale)):
                        set_cell(r, col, val)
            handled.update({debit_col, credit_col})

        if None not in (inflow_col, outflow_col, balance_col):
            scaled_in = [q2((originals[r].get(inflow_col) or Decimal("0")) * scale) for r in range(len(originals))]
            scaled_out = [q2((originals[r].get(outflow_col) or Decimal("0")) * scale) for r in range(len(originals))]
            for r in range(len(originals)):
                if originals[r].get(inflow_col) is not None:
                    set_cell(r, inflow_col, scaled_in[r])
                if originals[r].get(outflow_col) is not None:
                    set_cell(r, outflow_col, scaled_out[r])
            first = next((r for r in range(len(originals)) if originals[r].get(balance_col) is not None), None)
            if first is not None:
                opening = (originals[first][balance_col]
                           - (originals[first].get(inflow_col) or Decimal("0"))
                           + (originals[first].get(outflow_col) or Decimal("0")))
                running = q2(opening * scale)
                for r in range(len(originals)):
                    running += scaled_in[r] - scaled_out[r]
                    if originals[r].get(balance_col) is not None:
                        set_cell(r, balance_col, q2(running))
            handled.update({inflow_col, outflow_col, balance_col})

        for ridx, orig in enumerate(originals):
            for col, parsed in orig.items():
                if col not in handled:
                    set_cell(ridx, col, q2(parsed * scale))
    dst.parent.mkdir(parents=True, exist_ok=True)
    wb.save(dst)
    wb.close()
    return count


def main(argv=None) -> int:
    print(WARNING, file=sys.stderr)
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True, help="local input directory with the user's own ledgers")
    ap.add_argument("--output", required=True, help="output directory OUTSIDE the skill/repository tree")
    ap.add_argument("--mapping", required=True, help="JSON mapping file OUTSIDE the skill/repository tree")
    ap.add_argument("--date-shift-days", type=int, default=365, help="days to shift dates (default 365; 0 disables)")
    ap.add_argument("--amount-scale", default="1.37", help="uniform amount multiplier, e.g. 1.5 (default 1.37)")
    ap.add_argument("--acknowledge-legal-review", action="store_true",
                    help="record that the legal-review warning above was seen")
    args = ap.parse_args(argv)

    skill_root = Path(__file__).resolve().parents[1]
    repo_root = skill_root.parent
    in_dir, out_dir, mapping = Path(args.input), Path(args.output), Path(args.mapping)
    for label, target in (("output", out_dir), ("mapping file", mapping)):
        if is_inside(target, skill_root) or is_inside(target, repo_root):
            print(f"error: refusing {label} inside the skill/repository tree: {target}", file=sys.stderr)
            return 2
    if is_inside(out_dir, in_dir) or is_inside(in_dir, out_dir):
        print("error: input and output directories must not contain each other", file=sys.stderr)
        return 2
    if not in_dir.is_dir():
        print(f"error: input directory not found: {in_dir}", file=sys.stderr)
        return 1
    if not mapping.is_file():
        print(f"error: mapping file not found: {mapping}", file=sys.stderr)
        return 1
    try:
        scale = Decimal(args.amount_scale)
        if scale <= 0:
            raise ValueError("amount scale must be positive")
        raw_map = json.loads(mapping.read_text(encoding="utf-8-sig"))
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1
    replacements_map: dict[str, str] = {}
    masks: dict[str, str] = {}
    if isinstance(raw_map, dict):
        for key in ("replacements", "entities", "persons"):
            section = raw_map.get(key)
            if isinstance(section, dict):
                replacements_map.update({str(k): str(v) for k, v in section.items()})
        if isinstance(raw_map.get("account_masks"), dict):
            masks = {str(k): str(v) for k, v in raw_map["account_masks"].items()}
    replacements = sorted(replacements_map.items(), key=lambda kv: -len(kv[0]))

    files = sorted(p for p in in_dir.rglob("*") if p.is_file()
                   and p.resolve() != mapping.resolve()
                   and p.suffix.lower() in (".csv", ".tsv", ".xlsx"))
    if not files:
        print(f"error: no .csv/.tsv/.xlsx files under {in_dir}", file=sys.stderr)
        return 1
    processed = []
    try:
        for src in files:
            dst = out_dir / src.relative_to(in_dir)
            if src.suffix.lower() == ".xlsx":
                n = process_xlsx(src, dst, replacements, masks, args.date_shift_days, scale)
            else:
                n = process_csv(src, dst, replacements, masks, args.date_shift_days, scale)
            processed.append({"file": str(src.relative_to(in_dir)), "cells_or_rows": n})
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "local_use_only": True, "legal_review_required": True,
        "warning": WARNING, "acknowledged": bool(args.acknowledge_legal_review),
        "mapping_file_name": mapping.name, "date_shift_days": args.date_shift_days,
        "amount_scale": str(scale), "replacements_applied": len(replacements),
        "files_processed": processed,
        "note": "Pseudonymized data can still be personal data (GDPR, GLBA, PIPL); legal review is required.",
    }
    (out_dir / "_desensitize_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(WARNING)
    print(f"processed {len(processed)} file(s) -> {out_dir} (mapping content not copied)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
