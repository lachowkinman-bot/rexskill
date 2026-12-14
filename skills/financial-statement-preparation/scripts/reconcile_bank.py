#!/usr/bin/env python3
"""Match a bank statement to journal bank legs and classify each pair.

Matching: equal amount (bank inflow vs journal debit to 银行存款, or bank
outflow vs journal credit) within --date-window-days, closest date first.
Classification of a matched pair comes from the journal counterpart account,
which is the reliable evidence; bank wording alone (notably a bare
"实时缴税") is treated as ambiguous and only produces a suggestion.

Outputs in --output-dir: reconciliation.csv, unmatched.csv,
reconciliation_summary.json.
Exit codes: 0 all matched, 2 unmatched rows or bank-balance inconsistencies
remain, 1 input/IO error.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

BANK_CODE = "1002"


def parse_amount(raw) -> Decimal:
    if raw is None:
        return Decimal("0.00")
    s = str(raw).strip()
    if s in ("", "-", "—"):
        return Decimal("0.00")
    s = s.replace(",", "").replace("¥", "").replace("￥", "").replace(" ", "")
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    try:
        return Decimal(s).quantize(Decimal("0.01"))
    except InvalidOperation:
        raise ValueError(f"cannot parse amount {raw!r}") from None


def parse_date(raw):
    s = str(raw).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y%m%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"cannot parse date {raw!r}")


def read_csv(path: Path):
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return [{(k or "").strip(): (v or "").strip() for k, v in row.items()}
                for row in csv.DictReader(fh)]


def pick(row: dict, names: list[str], default=""):
    lower = {k.lower(): v for k, v in row.items()}
    for n in names:
        if n in row and row[n] != "":
            return row[n]
        if n.lower() in lower and lower[n.lower()] != "":
            return lower[n.lower()]
    return default


CLASS_BY_CODE = [
    ("3001", "capital_injection", "股东投资（资本注入）"),
    ("5001", "sales_receipt", "销售收款（营业收入）"),
    ("1122", "receivable_collection", "收回应收账款"),
    ("221101", "wage_payment", "工资发放"),
    ("221102", "social_insurance_payment", "社保缴纳"),
    ("222101", "vat_payment", "增值税缴纳"),
    ("5403", "stamp_tax_payment", "印花税缴纳（税金及附加）"),
    ("560203", "bank_fee", "银行手续费"),
    ("560204", "rent_payment", "租金支付"),
    ("560301", "interest_income", "利息收入"),
    ("1405", "inventory_purchase", "采购付款"),
    ("2202", "payable_payment", "偿还应付账款"),
    ("5602", "administrative_expense", "管理费用支出"),
    ("5603", "finance_expense", "财务费用支出"),
]


def classify_by_counterpart(codes: list[str]):
    for code in codes:
        for prefix, slug, label in CLASS_BY_CODE:
            if code == prefix or code.startswith(prefix):
                return slug, label
    return "matched_other", "已匹配（其他科目）"


def suggest_from_summary(summary: str, amount: Decimal):
    """Heuristic only; the caller must surface it as a suggestion, not a fact."""
    s = summary
    if "投资" in s:
        return "capital_injection", "摘要含投资，按资本注入核查"
    if "结息" in s or "利息" in s:
        return "interest_income", "摘要含结息/利息，按利息收入核查"
    if "工资" in s or "薪酬" in s:
        return "wage_payment", "摘要含工资，按工资发放核查"
    if "社保" in s or "社会保险" in s:
        return "social_insurance_payment", "摘要含社保，按社保缴纳核查"
    if "实时缴税" in s or "缴税" in s or "税务" in s:
        if amount < Decimal("100"):
            return "needs_review", "小额缴税：可能是印花税，必须用税务回单或计提记录确认"
        return "needs_review", "仅有缴税摘要：增值税/社保/其他税费无法区分，必须用税务回单、计提金额与同日工资上下文确认"
    if "手续费" in s or "账户管理" in s or "短信" in s:
        return "bank_fee", "摘要含手续费类，按银行手续费核查"
    if "租金" in s:
        return "rent_payment", "摘要含租金，按租金支付核查"
    if "货款" in s or "销售" in s:
        return "needs_review", "摘要含货款/销售：还需确认是销售收款还是采购付款"
    return "unknown", "摘要不足以判断业务实质，需要原始凭证"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bank", required=True, help="bank statement CSV (date,summary,inflow,outflow,balance)")
    ap.add_argument("--journal", required=True, help="journal CSV (entry_id,date,account_code,account_name,debit,credit,summary)")
    ap.add_argument("--output-dir", default="reconciliation_output",
                    help="output directory (default: ./reconciliation_output)")
    ap.add_argument("--date-window-days", type=int, default=3,
                    help="max |bank date - journal date| in days for a match")
    args = ap.parse_args(argv)

    bank_path, journal_path = Path(args.bank), Path(args.journal)
    for p in (bank_path, journal_path):
        if not p.is_file():
            print(f"error: file not found: {p}", file=sys.stderr)
            return 1
    try:
        bank_raw = read_csv(bank_path)
        journal_raw = read_csv(journal_path)
        banks = []
        for i, r in enumerate(bank_raw):
            banks.append({
                "row": i + 2, "date": parse_date(pick(r, ["date", "日期", "交易日期"])),
                "summary": pick(r, ["summary", "摘要", "说明"]),
                "inflow": parse_amount(pick(r, ["inflow", "收入金额", "debit", "借方金额"], "0")),
                "outflow": parse_amount(pick(r, ["outflow", "支出金额", "credit", "贷方金额"], "0")),
                "balance": parse_amount(pick(r, ["balance", "余额"], "")) if pick(r, ["balance", "余额"], "") != "" else None,
            })
        # Journal bank legs, with counterpart legs grouped by entry.
        groups: dict[str, list[dict]] = {}
        for r in journal_raw:
            key = pick(r, ["entry_id", "分录编号", "凭证号"]) or f"{pick(r, ['date','日期'])}|{pick(r, ['summary','摘要'])}"
            groups.setdefault(key, []).append(r)
        legs = []
        for r in journal_raw:
            code = pick(r, ["account_code", "科目代码", "科目编码"]).strip()
            name = pick(r, ["account_name", "科目名称", "科目"])
            if code != BANK_CODE and "银行存款" not in name:
                continue
            entry_id = pick(r, ["entry_id", "分录编号", "凭证号"])
            gkey = entry_id or f"{pick(r, ['date','日期'])}|{pick(r, ['summary','摘要'])}"
            counterparts = [x for x in groups.get(gkey, [])
                            if pick(x, ["account_code", "科目代码", "科目编码"]).strip() != code]
            legs.append({
                "entry_id": entry_id, "date": parse_date(pick(r, ["date", "日期"])),
                "summary": pick(r, ["summary", "摘要"]),
                "debit": parse_amount(pick(r, ["debit", "借方金额"], "0")),
                "credit": parse_amount(pick(r, ["credit", "贷方金额"], "0")),
                "counterpart_codes": [pick(x, ["account_code", "科目代码", "科目编码"]).strip() for x in counterparts],
                "counterpart_names": [pick(x, ["account_name", "科目名称", "科目"]) for x in counterparts],
                "used": False,
            })
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1

    # Bank running-balance consistency (subsequent rows only).
    inconsistencies = []
    for prev, cur in zip(banks, banks[1:]):
        if prev["balance"] is None or cur["balance"] is None:
            continue
        expected = prev["balance"] + cur["inflow"] - cur["outflow"]
        if expected != cur["balance"]:
            inconsistencies.append({
                "source": "bank_statement", "date": cur["date"].isoformat(),
                "summary": cur["summary"], "amount_inflow": str(cur["inflow"]),
                "amount_outflow": str(cur["outflow"]),
                "reason": f"running balance mismatch: expected {expected}, file says {cur['balance']}",
                "suggested_classification": "needs_review",
            })

    recon, unmatched = [], []
    for b in sorted(banks, key=lambda x: (x["date"], x["row"])):
        candidates = []
        for leg in legs:
            if leg["used"]:
                continue
            same_amount = ((b["inflow"] > 0 and leg["debit"] == b["inflow"]) or
                           (b["outflow"] > 0 and leg["credit"] == b["outflow"]))
            delta = abs((b["date"] - leg["date"]).days)
            if same_amount and delta <= args.date_window_days:
                candidates.append((delta, leg))
        if candidates:
            candidates.sort(key=lambda t: t[0])
            leg = candidates[0][1]
            leg["used"] = True
            slug, label = classify_by_counterpart(leg["counterpart_codes"])
            recon.append({
                "bank_date": b["date"].isoformat(), "bank_summary": b["summary"],
                "inflow": str(b["inflow"]), "outflow": str(b["outflow"]),
                "balance": "" if b["balance"] is None else str(b["balance"]),
                "journal_entry_id": leg["entry_id"], "journal_date": leg["date"].isoformat(),
                "journal_summary": leg["summary"],
                "counterpart_accounts": ";".join(
                    f"{c} {n}".strip() for c, n in zip(leg["counterpart_codes"], leg["counterpart_names"])),
                "classification": slug, "classification_label": label, "status": "matched",
                "note": "classified from journal counterpart account",
            })
        else:
            amount = b["inflow"] if b["inflow"] > 0 else b["outflow"]
            slug, why = suggest_from_summary(b["summary"], amount)
            unmatched.append({
                "source": "bank_statement", "date": b["date"].isoformat(), "summary": b["summary"],
                "amount_inflow": str(b["inflow"]), "amount_outflow": str(b["outflow"]),
                "counterpart_accounts": "", "reason": "no journal bank leg with equal amount in date window",
                "suggested_classification": slug, "suggestion_note": why,
            })
    for leg in legs:
        if not leg["used"]:
            slug, label = classify_by_counterpart(leg["counterpart_codes"])
            unmatched.append({
                "source": "journal", "date": leg["date"].isoformat(), "summary": leg["summary"],
                "amount_inflow": str(leg["debit"]), "amount_outflow": str(leg["credit"]),
                "counterpart_accounts": ";".join(leg["counterpart_codes"]),
                "reason": "journal bank leg has no bank-statement row",
                "suggested_classification": slug, "suggestion_note": label,
            })
    unmatched.extend(inconsistencies)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    def write(name, fields, rows):
        with (out_dir / name).open("w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            for r in rows:
                w.writerow({k: r.get(k, "") for k in fields})
    write("reconciliation.csv",
          ["bank_date", "bank_summary", "inflow", "outflow", "balance", "journal_entry_id",
           "journal_date", "journal_summary", "counterpart_accounts", "classification",
           "classification_label", "status", "note"], recon)
    write("unmatched.csv",
          ["source", "date", "summary", "amount_inflow", "amount_outflow",
           "counterpart_accounts", "reason", "suggested_classification", "suggestion_note"], unmatched)
    summary = {
        "bank_rows": len(banks), "journal_bank_legs": len(legs),
        "matched": len(recon), "unmatched": len(unmatched),
        "balance_inconsistencies": len(inconsistencies),
        "bank_inflow_total": str(sum((b["inflow"] for b in banks), Decimal("0"))),
        "bank_outflow_total": str(sum((b["outflow"] for b in banks), Decimal("0"))),
        "final_bank_balance": "" if not banks or banks[-1]["balance"] is None else str(banks[-1]["balance"]),
    }
    (out_dir / "reconciliation_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"matched={len(recon)} unmatched={len(unmatched)} -> {out_dir}")
    for u in unmatched:
        print(f"UNMATCHED {u['source']} {u['date']} {u['summary']}: {u['reason']}", file=sys.stderr)
    return 2 if unmatched else 0


if __name__ == "__main__":
    sys.exit(main())
