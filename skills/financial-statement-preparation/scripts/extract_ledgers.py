#!/usr/bin/env python3
"""Normalize .xlsx/.csv ledgers from an input directory to CSV + manifest.

Recognizes bank statements, journals (序时账/分录), opening trial balances
(期初/科目余额表) and tax-payment tables by file name, sheet name and
headers. Column aliases in Chinese and English are accepted; amounts may
carry thousand separators, a currency symbol, or parentheses for negatives.

Outputs under --output: journal.csv, opening_trial_balance.csv,
bank_statement.csv, tax_payments.csv (only if found) and manifest.json with
row counts, totals and per-file assumptions (nothing is silently invented).

Exit codes: 0 success, 1 missing/unreadable/unrecognized input or bad row.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

ALIASES = {
    "date": ["date", "日期", "交易日期", "凭证日期", "发生日期"],
    "account_code": ["account_code", "科目代码", "科目编码", "代码", "科目编号"],
    "account_name": ["account_name", "科目名称", "科目", "账户名称", "会计科目"],
    "debit": ["debit", "借方", "借方金额", "借方发生额"],
    "credit": ["credit", "贷方", "贷方金额", "贷方发生额"],
    "summary": ["summary", "摘要", "说明", "业务摘要", "备注"],
    "entry_id": ["entry_id", "分录编号", "凭证号", "凭证编号", "序号"],
    "inflow": ["inflow", "收入金额", "收款金额", "入账金额"],
    "outflow": ["outflow", "支出金额", "付款金额", "出账金额"],
    "balance": ["balance", "余额", "账户余额", "交易后余额"],
    "amount": ["amount", "amount_paid", "金额", "缴款金额", "付款金额"],
    "tax_type": ["tax_type", "税种", "税费类型", "税目"],
    "receipt_no": ["receipt_no", "回单编号", "缴款编号"],
}
# Debit-as-inflow is the bookkeeping perspective for bank rows that only
# carry debit/credit columns; it is recorded in the manifest when used.
HEADER_LOOKUP = {}
for canon, names in ALIASES.items():
    for n in names:
        HEADER_LOOKUP[n.lower().replace(" ", "")] = canon


def canon_header(raw) -> str | None:
    if raw is None:
        return None
    key = str(raw).strip().lower().replace(" ", "").replace("　", "")
    return HEADER_LOOKUP.get(key)


def parse_amount(raw, where: str) -> Decimal:
    if raw is None:
        return Decimal("0.00")
    if isinstance(raw, (int, float)):
        return Decimal(str(raw)).quantize(Decimal("0.01"))
    s = str(raw).strip()
    if s in ("", "-", "—", "–"):
        return Decimal("0.00")
    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative = True
        s = s[1:-1]
    s = s.replace(",", "").replace("，", "").replace("¥", "").replace("￥", "").replace(" ", "")
    if s.startswith("-"):
        negative = True
        s = s[1:]
    try:
        val = Decimal(s)
    except InvalidOperation:
        raise ValueError(f"{where}: cannot parse amount {raw!r}") from None
    return (-val if negative else val).quantize(Decimal("0.01"))


def parse_date(raw, where: str) -> str:
    if isinstance(raw, datetime):
        return raw.date().isoformat()
    if isinstance(raw, date):
        return raw.isoformat()
    s = str(raw).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y%m%d"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f"{where}: cannot parse date {raw!r} (expected YYYY-MM-DD)")


def clean_code(raw) -> str:
    s = str(raw).strip()
    if re.fullmatch(r"\d+\.0", s):
        s = s[:-2]
    return s


def classify(name: str) -> str | None:
    n = name.lower()
    if any(k in n for k in ("bank", "银行流水", "对账单", "流水")) and "tax" not in n and "税务" not in n:
        return "bank"
    if any(k in n for k in ("tax", "税务", "缴款", "回单")):
        return "tax"
    if any(k in n for k in ("opening", "期初", "余额表", "trial")):
        return "opening"
    if any(k in n for k in ("journal", "分录", "序时账", "凭证", "明细账", "账簿")):
        return "journal"
    return None


def sniff_rows(path: Path):
    """Yield (source_label, headers_canonical, row_dicts, assumptions)."""
    assumptions: list[str] = []
    suffix = path.suffix.lower()
    if suffix == ".csv" or suffix == ".tsv":
        text = path.read_text(encoding="utf-8-sig")
        lines = [ln for ln in text.splitlines() if ln.strip()]
        if not lines:
            return []
        delim = max((",", "\t", ";"), key=lambda d: lines[0].count(d))
        reader = csv.reader(lines, delimiter=delim)
        all_rows = list(reader)
        headers = [canon_header(h) for h in all_rows[0]]
        out = []
        for i, raw in enumerate(all_rows[1:], start=2):
            row = {headers[j]: raw[j] if j < len(raw) else ""
                   for j in range(len(headers)) if headers[j]}
            row["_row"] = i
            out.append(row)
        return [(path.name, headers, out, assumptions)]
    if suffix == ".xlsx":
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True, data_only=True)
        results = []
        try:
            for ws in wb.worksheets:
                sheet_rows = list(ws.iter_rows(values_only=True))
                first = 0
                while first < len(sheet_rows) and all(v is None or str(v).strip() == "" for v in sheet_rows[first]):
                    first += 1
                if first >= len(sheet_rows):
                    continue
                headers = [canon_header(h) for h in sheet_rows[first]]
                if not any(headers):
                    continue
                out = []
                for i, raw in enumerate(sheet_rows[first + 1:], start=first + 2):
                    if all(v is None or str(v).strip() == "" for v in raw):
                        continue
                    row = {headers[j]: raw[j] if j < len(raw) else None
                           for j in range(len(headers)) if headers[j]}
                    row["_row"] = i
                    out.append(row)
                results.append((f"{path.name}!{ws.title}", headers, out, assumptions))
        finally:
            wb.close()
        return results
    return []


def to_journal(rows, source, warnings):
    out = []
    for r in rows:
        where = f"{source} row {r.get('_row')}"
        debit = parse_amount(r.get("debit", 0), where)
        credit = parse_amount(r.get("credit", 0), where)
        if debit and credit:
            warnings.append(f"{where}: both debit and credit present; kept as-is")
        if debit < 0 or credit < 0:
            warnings.append(f"{where}: negative debit/credit kept (red-letter entry?)")
        out.append({
            "entry_id": str(r.get("entry_id", "") or "").strip(),
            "date": parse_date(r.get("date"), where),
            "account_code": clean_code(r.get("account_code", "")),
            "account_name": str(r.get("account_name", "") or "").strip(),
            "debit": str(debit), "credit": str(credit),
            "summary": str(r.get("summary", "") or "").strip(),
            "source_file": source, "source_row": r.get("_row"),
        })
    return out


def to_opening(rows, source, warnings):
    out = []
    for r in rows:
        where = f"{source} row {r.get('_row')}"
        debit = parse_amount(r.get("debit", 0), where)
        credit = parse_amount(r.get("credit", 0), where)
        if debit and credit:
            warnings.append(f"{where}: opening row has both sides; kept as-is")
        out.append({
            "account_code": clean_code(r.get("account_code", "")),
            "account_name": str(r.get("account_name", "") or "").strip(),
            "debit": str(debit), "credit": str(credit),
            "source_file": source, "source_row": r.get("_row"),
        })
    return out


def to_bank(rows, source, warnings):
    out = []
    for r in rows:
        where = f"{source} row {r.get('_row')}"
        inflow = parse_amount(r.get("inflow", r.get("debit", 0)), where)
        outflow = parse_amount(r.get("outflow", r.get("credit", 0)), where)
        if "inflow" not in r and "debit" in r:
            warnings.append(f"{source}: bank debit/credit mapped debit->inflow, credit->outflow (verify direction)")
        out.append({
            "date": parse_date(r.get("date"), where),
            "summary": str(r.get("summary", "") or "").strip(),
            "inflow": str(inflow), "outflow": str(outflow),
            "balance": str(parse_amount(r.get("balance", 0), where)) if r.get("balance") not in (None, "") else "",
            "source_file": source, "source_row": r.get("_row"),
        })
    return out


def to_tax(rows, source):
    out = []
    for r in rows:
        where = f"{source} row {r.get('_row')}"
        out.append({
            "date": parse_date(r.get("date"), where),
            "summary": str(r.get("summary", "") or "").strip(),
            "amount_paid": str(parse_amount(r.get("amount", r.get("debit", 0)), where)),
            "tax_type": str(r.get("tax_type", "") or "").strip(),
            "receipt_no": str(r.get("receipt_no", "") or "").strip(),
            "source_file": source, "source_row": r.get("_row"),
        })
    return out


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True, help="directory containing ledger files")
    ap.add_argument("--output", required=True, help="directory for normalized CSV output")
    ap.add_argument("--entity", default="", help="entity name recorded in the manifest (optional)")
    args = ap.parse_args(argv)

    in_dir, out_dir = Path(args.input), Path(args.output)
    if not in_dir.is_dir():
        print(f"error: input directory not found: {in_dir}", file=sys.stderr)
        return 1
    files = sorted(p for p in in_dir.rglob("*")
                   if p.is_file() and p.suffix.lower() in (".xlsx", ".csv", ".tsv")
                   and p.name != "manifest.json")
    if not files:
        print(f"error: no .xlsx/.csv/.tsv files under {in_dir}", file=sys.stderr)
        return 1

    journal, opening, bank, tax = [], [], [], []
    warnings, sources = [], []
    try:
        for path in files:
            kind = classify(path.name)
            for label, headers, rows, _assump in sniff_rows(path):
                sheet_kind = classify(label.split("!", 1)[-1]) if "!" in label else None
                use = sheet_kind or kind
                if len({h for h in headers if h}) == 0:
                    warnings.append(f"{label}: no recognized headers; skipped")
                    continue
                if use is None:
                    headers_set = {h for h in headers if h}
                    if {"account_code", "debit", "credit", "date"} <= headers_set:
                        use = "journal"
                    elif {"account_code", "debit", "credit"} <= headers_set:
                        use = "opening"
                    elif {"date", "inflow", "outflow"} <= headers_set or {"date", "balance"} <= headers_set:
                        use = "bank"
                    else:
                        warnings.append(f"{label}: kind not recognized; skipped")
                        continue
                if use == "journal":
                    journal.extend(to_journal(rows, label, warnings))
                elif use == "opening":
                    opening.extend(to_opening(rows, label, warnings))
                elif use == "bank":
                    bank.extend(to_bank(rows, label, warnings))
                elif use == "tax":
                    tax.extend(to_tax(rows, label))
                sources.append({"file": label, "kind": use, "rows": len(rows)})
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if not journal and not opening and not bank:
        print("error: no journal, opening balance or bank rows recognized", file=sys.stderr)
        return 1

    out_dir.mkdir(parents=True, exist_ok=True)
    journal_fields = ["entry_id", "date", "account_code", "account_name", "debit", "credit", "summary", "source_file", "source_row"]
    opening_fields = ["account_code", "account_name", "debit", "credit", "source_file", "source_row"]
    bank_fields = ["date", "summary", "inflow", "outflow", "balance", "source_file", "source_row"]
    tax_fields = ["date", "summary", "amount_paid", "tax_type", "receipt_no", "source_file", "source_row"]
    write_csv(out_dir / "journal.csv", journal_fields, journal)
    write_csv(out_dir / "opening_trial_balance.csv", opening_fields, opening)
    write_csv(out_dir / "bank_statement.csv", bank_fields, bank)
    if tax:
        write_csv(out_dir / "tax_payments.csv", tax_fields, tax)

    def total(rows_, key):
        return str(sum((Decimal(r[key]) for r in rows_), Decimal("0")))

    manifest = {
        "entity": args.entity, "sources": sources, "warnings": warnings,
        "counts": {"journal": len(journal), "opening": len(opening), "bank": len(bank), "tax": len(tax)},
        "journal_debit_total": total(journal, "debit"), "journal_credit_total": total(journal, "credit"),
        "opening_debit_total": total(opening, "debit"), "opening_credit_total": total(opening, "credit"),
        "note": "Journal balance is verified by validate_balance.py, not assumed here.",
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    print(f"normalized: journal={len(journal)} opening={len(opening)} bank={len(bank)} tax={len(tax)} -> {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
