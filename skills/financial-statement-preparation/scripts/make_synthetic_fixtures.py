#!/usr/bin/env python3
"""Generate a fully fictional, balanced three-month bookkeeping fixture.

Writes a balanced book and a deliberately unbalanced variant (one journal
entry omitted) so reconciliation failure paths can be exercised. All entity
and person names are fictional placeholders such as 示例贸易有限公司（虚构）.

Exit codes: 0 success, 1 generation/verification failure, 2 bad arguments
or a refused overwrite.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import shutil
import sys
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ENTITY = "示例贸易有限公司（虚构）"
SHAREHOLDER = "示例股东甲（虚构）"
EMPLOYEE = "示例员工甲（虚构）"
CENT = Decimal("0.01")


def d2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def money(cents: int) -> Decimal:
    return (Decimal(cents) / Decimal(100)).quantize(CENT)


class Book:
    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)
        self.journal: list[dict] = []
        self.seq = 0
        self.ar_balance = Decimal("15000.00")   # opening 1122
        self.ap_balance = Decimal("25000.00")   # opening 2202
        self.vat_payable = Decimal("5000.00")   # opening 222101
        self.prior_vat_net = Decimal("5000.00")

    def rmb(self, lo: int, hi: int) -> Decimal:
        return money(self.rng.randint(lo, hi))

    def entry(self, on: date, summary: str, legs: list[tuple[str, str, Decimal, Decimal]],
              bank_summary: str | None = None) -> str:
        total_d = sum((x[2] for x in legs), Decimal("0"))
        total_c = sum((x[3] for x in legs), Decimal("0"))
        if d2(total_d) != d2(total_c):
            raise ValueError(f"unbalanced entry {summary} on {on}: {total_d} != {total_c}")
        self.seq += 1
        entry_id = f"JE{on.year}{on.month:02d}{self.seq:03d}"
        for code, name, debit, credit in legs:
            self.journal.append({
                "entry_id": entry_id, "date": on.isoformat(), "account_code": code,
                "account_name": name, "debit": str(d2(debit)), "credit": str(d2(credit)),
                "summary": summary, "_bank_summary": bank_summary or summary,
                "_seq": self.seq,
            })
        return entry_id

    def build(self) -> None:
        vat_rate = Decimal("0.13")
        for month in (1, 2, 3):
            y, m = 2026, month
            # --- sales: cash (gross) and on credit (gross) ---
            cash_net = self.rmb(4_200_000, 5_000_000)
            cash_vat = d2(cash_net * vat_rate)
            cash_gross = cash_net + cash_vat
            self.entry(date(y, m, 2), "销售商品收到款", [
                ("1002", "银行存款", cash_gross, Decimal("0")),
                ("500101", "主营业务收入", Decimal("0"), cash_net),
                ("222101", "应交税费—增值税", Decimal("0"), cash_vat),
            ])
            credit_net = self.rmb(1_500_000, 2_000_000)
            credit_vat = d2(credit_net * vat_rate)
            credit_gross = credit_net + credit_vat
            self.entry(date(y, m, 5), "销售商品形成应收", [
                ("1122", "应收账款", credit_gross, Decimal("0")),
                ("500101", "主营业务收入", Decimal("0"), credit_net),
                ("222101", "应交税费—增值税", Decimal("0"), credit_vat),
            ])
            self.ar_balance += credit_gross
            sales_net_total = cash_net + credit_net
            output_vat = cash_vat + credit_vat

            # --- purchases: on credit and cash (net + input VAT) ---
            pur_net = self.rmb(2_200_000, 3_000_000)
            pur_vat = d2(pur_net * vat_rate)
            pur_gross = pur_net + pur_vat
            self.entry(date(y, m, 7), "购入商品形成应付", [
                ("1405", "库存商品", pur_net, Decimal("0")),
                ("222101", "应交税费—增值税", pur_vat, Decimal("0")),
                ("2202", "应付账款", Decimal("0"), pur_gross),
            ])
            self.ap_balance += pur_gross
            input_vat = pur_vat

            if month == 2:
                capital = Decimal("12000.00")
                self.entry(date(y, m, 9), f"收到{SHAREHOLDER}投资款", [
                    ("1002", "银行存款", capital, Decimal("0")),
                    ("300101", "实收资本—示例股东甲", Decimal("0"), capital),
                ], bank_summary="投资款")

            cash_pur_net = self.rmb(300_000, 500_000)
            cash_pur_vat = d2(cash_pur_net * vat_rate)
            cash_pur_gross = cash_pur_net + cash_pur_vat
            self.entry(date(y, m, 10), "购入商品现金付款", [
                ("1405", "库存商品", cash_pur_net, Decimal("0")),
                ("222101", "应交税费—增值税", cash_pur_vat, Decimal("0")),
                ("1002", "银行存款", Decimal("0"), cash_pur_gross),
            ])
            input_vat += cash_pur_vat
            vat_net_month = output_vat - input_vat

            # --- collect receivables / pay payables (capped at balances) ---
            collect = min(self.ar_balance, self.rmb(1_800_000, 2_800_000))
            if collect > 0:
                self.entry(date(y, m, 12), "收回应收账款", [
                    ("1002", "银行存款", collect, Decimal("0")),
                    ("1122", "应收账款", Decimal("0"), collect),
                ])
                self.ar_balance -= collect
            pay_ap = min(self.ap_balance, self.rmb(1_200_000, 2_000_000))
            if pay_ap > 0:
                self.entry(date(y, m, 13), "偿还应付账款", [
                    ("2202", "应付账款", pay_ap, Decimal("0")),
                    ("1002", "银行存款", Decimal("0"), pay_ap),
                ])
                self.ap_balance -= pay_ap

            # --- wages: accrue first, then pay; social via ambiguous summary ---
            wage = self.rmb(1_500_000, 1_800_000)
            social = self.rmb(450_000, 550_000)
            self.entry(date(y, m, 15), "计提当月工资及社保", [
                ("560201", "管理费用—工资", wage, Decimal("0")),
                ("560202", "管理费用—社保", social, Decimal("0")),
                ("221101", "应付职工薪酬—工资", Decimal("0"), wage),
                ("221102", "应付职工薪酬—社保", Decimal("0"), social),
            ])
            self.entry(date(y, m, 16), f"发放工资给{EMPLOYEE}", [
                ("221101", "应付职工薪酬—工资", wage, Decimal("0")),
                ("1002", "银行存款", Decimal("0"), wage),
            ], bank_summary="工资发放")
            # Month 1 and 3 deliberately use the vague bank wording; only the
            # journal counterpart (221102) and the wage context resolve it.
            social_bank_summary = "实时缴税" if month in (1, 3) else "社保缴纳"
            self.entry(date(y, m, 17), "缴纳社保", [
                ("221102", "应付职工薪酬—社保", social, Decimal("0")),
                ("1002", "银行存款", Decimal("0"), social),
            ], bank_summary=social_bank_summary)

            # --- pay prior-month VAT (settlement of payable, not an expense) ---
            if self.prior_vat_net > 0:
                self.entry(date(y, m, 18), "缴纳上月增值税", [
                    ("222101", "应交税费—增值税", self.prior_vat_net, Decimal("0")),
                    ("1002", "银行存款", Decimal("0"), self.prior_vat_net),
                ], bank_summary="实时缴税")
            self.prior_vat_net = vat_net_month

            # --- small stamp tax: expense via 税金及附加, not a payable settlement ---
            stamp = self.rmb(531, 1899)
            self.entry(date(y, m, 20), "缴纳印花税", [
                ("5403", "税金及附加", stamp, Decimal("0")),
                ("1002", "银行存款", Decimal("0"), stamp),
            ], bank_summary="实时缴税")

            # --- bank fee, rent, interest, depreciation, COGS ---
            fee = self.rmb(5000, 8000)
            self.entry(date(y, m, 21), "银行账户管理费", [
                ("560203", "管理费用—其他", fee, Decimal("0")),
                ("1002", "银行存款", Decimal("0"), fee),
            ], bank_summary="账户管理费")
            rent = self.rmb(600_000, 750_000)
            self.entry(date(y, m, 22), "支付当月租金", [
                ("560204", "管理费用—租金", rent, Decimal("0")),
                ("1002", "银行存款", Decimal("0"), rent),
            ], bank_summary="租金支付")
            interest = self.rmb(12050, 42099) if month == 3 else self.rmb(10000, 16000)
            self.entry(date(y, m, 25), "银行结息", [
                ("1002", "银行存款", interest, Decimal("0")),
                ("560301", "财务费用—利息收入", Decimal("0"), interest),
            ], bank_summary="结息")
            ratio = Decimal("0.52")
            cogs = d2(sales_net_total * ratio)
            self.entry(date(y, m, 28), "结转当月销售成本", [
                ("5401", "主营业务成本", cogs, Decimal("0")),
                ("1405", "库存商品", Decimal("0"), cogs),
            ])
            self.entry(date(y, m, 28), "计提固定资产折旧", [
                ("560205", "管理费用—折旧费", Decimal("800.00"), Decimal("0")),
                ("1602", "累计折旧", Decimal("0"), Decimal("800.00")),
            ])


OPENING = [
    ("1001", "库存现金", "5000.00", "0.00"),
    ("1002", "银行存款", "80000.00", "0.00"),
    ("1122", "应收账款", "15000.00", "0.00"),
    ("1405", "库存商品", "30000.00", "0.00"),
    ("1601", "固定资产", "40000.00", "0.00"),
    ("2202", "应付账款", "0.00", "25000.00"),
    ("222101", "应交税费—增值税", "0.00", "5000.00"),
    ("2241", "其他应付款", "0.00", "10000.00"),
    ("300101", "实收资本—示例股东甲", "0.00", "80000.00"),
    ("3103", "本年利润", "0.00", "0.00"),
    ("3104", "利润分配—未分配利润", "0.00", "50000.00"),
]


def bank_rows(journal: list[dict]) -> list[dict]:
    opening_bank = Decimal("80000.00")
    balance = opening_bank
    legs = [r for r in journal if r["account_code"] == "1002"]
    legs.sort(key=lambda r: (r["date"], r["_seq"]))
    rows = []
    for leg in legs:
        inflow = Decimal(leg["debit"])
        outflow = Decimal(leg["credit"])
        balance += inflow - outflow
        if balance < 0:
            raise ValueError("synthetic bank balance went negative; seed/amounts unsuitable")
        rows.append({
            "date": leg["date"], "summary": leg["_bank_summary"],
            "inflow": str(d2(inflow)), "outflow": str(d2(outflow)),
            "balance": str(d2(balance)),
        })
    return rows


def tax_rows(journal: list[dict]) -> list[dict]:
    rows = []
    seen = set()
    for r in journal:
        if r["account_code"] != "1002":
            continue
        if "增值税" in r["summary"]:
            tax_type, key = "增值税", (r["date"], "增值税")
        elif "印花税" in r["summary"]:
            tax_type, key = "印花税", (r["date"], "印花税")
        else:
            continue
        if key in seen:
            continue
        seen.add(key)
        rows.append({
            "date": r["date"], "summary": r["summary"], "amount_paid": r["credit"],
            "tax_type": tax_type, "receipt_no": f"TX{len(rows) + 1:04d}",
        })
    return rows


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fieldnames})


def write_xlsx(path: Path, sheet: str, headers: list[str], rows: list[list]) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = sheet
    fill = PatternFill("solid", fgColor="D9E2F3")
    for c, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=c, value=h)
        cell.font = Font(bold=True)
        cell.fill = fill
    for r_i, row in enumerate(rows, start=2):
        for c_i, v in enumerate(row, start=1):
            cell = ws.cell(row=r_i, column=c_i, value=v)
            header = headers[c_i - 1]
            if header in ("debit", "credit", "inflow", "outflow", "balance"):
                cell.value = float(v) if v not in ("", None) else None
                cell.number_format = "#,##0.00;-#,##0.00"
    for c_i, h in enumerate(headers, start=1):
        width = max(12, min(34, len(h) + 8))
        ws.column_dimensions[get_column_letter(c_i)].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    wb.save(path)


def emit_book(root: Path, journal: list[dict], balanced: bool, seed: int,
              bank_journal: list[dict] | None = None) -> dict:
    clean = [{k: r[k] for k in ("entry_id", "date", "account_code", "account_name", "debit", "credit", "summary")}
             for r in journal]
    # Bank statement reflects bank_journal when given. The unbalanced variant
    # passes the full journal here while its own journal drops one entry, so
    # that bank row is left unmatched on purpose.
    rows = bank_rows(bank_journal if bank_journal is not None else journal)
    manifest = {
        "entity": ENTITY, "fictional": True, "seed": seed,
        "period": "2026-01 to 2026-03", "balanced_expected": balanced,
        "files": ["opening_trial_balance.xlsx", "journal_entries.xlsx",
                  "bank_statement.csv", "tax_receipts.csv"],
        "journal_rows": len(clean), "bank_rows": len(rows),
    }
    if not balanced:
        manifest["note"] = "Deliberately unbalanced: one bank-fee journal entry is omitted."
    root.mkdir(parents=True, exist_ok=True)
    write_xlsx(root / "opening_trial_balance.xlsx", "期初科目余额表",
               ["account_code", "account_name", "debit", "credit"],
               [list(r) for r in OPENING])
    write_xlsx(root / "journal_entries.xlsx", "序时账",
               ["entry_id", "date", "account_code", "account_name", "debit", "credit", "summary"],
               [[r["entry_id"], r["date"], r["account_code"], r["account_name"],
                 r["debit"], r["credit"], r["summary"]] for r in clean])
    write_csv(root / "bank_statement.csv",
              ["date", "summary", "inflow", "outflow", "balance"], rows)
    write_csv(root / "tax_receipts.csv",
              ["date", "summary", "amount_paid", "tax_type", "receipt_no"],
              tax_rows(journal))
    (root / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output-root", default=None,
                    help="output root (default: <skill>/examples)")
    ap.add_argument("--seed", type=int, default=20260214, help="deterministic seed")
    ap.add_argument("--overwrite", action="store_true",
                    help="replace previously generated balanced/unbalanced folders")
    args = ap.parse_args(argv)

    skill_root = Path(__file__).resolve().parents[1]
    root = Path(args.output_root) if args.output_root else skill_root / "examples"
    root = root.resolve()
    balanced_dir, unbalanced_dir = root / "balanced", root / "unbalanced"
    for target in (balanced_dir, unbalanced_dir):
        if target.exists() and any(target.iterdir()) and not args.overwrite:
            print(f"error: {target} already has files; pass --overwrite to regenerate", file=sys.stderr)
            return 2
    if args.overwrite:
        for target in (balanced_dir, unbalanced_dir):
            if target.exists():
                shutil.rmtree(target)

    try:
        book = Book(args.seed)
        book.build()
        full_journal = book.journal
        # Verify double entry and bank continuity on the balanced book.
        td = sum((Decimal(r["debit"]) for r in full_journal), Decimal("0"))
        tc = sum((Decimal(r["credit"]) for r in full_journal), Decimal("0"))
        if td != tc:
            print(f"error: generated journal unbalanced: debit {td} credit {tc}", file=sys.stderr)
            return 1
        rows = bank_rows(full_journal)
        if not rows:
            print("error: generated no bank rows", file=sys.stderr)
            return 1
        m_bal = emit_book(balanced_dir, full_journal, balanced=True, seed=args.seed)

        # Unbalanced variant: drop the March bank-fee entry (3 journal rows).
        fee_ids = [r["entry_id"] for r in full_journal
                   if r["date"].startswith("2026-03") and "账户管理费" in r["summary"]]
        if not fee_ids:
            print("error: could not locate March bank-fee entry to omit", file=sys.stderr)
            return 1
        broken = [r for r in full_journal if r["entry_id"] not in fee_ids]
        m_unb = emit_book(unbalanced_dir, broken, balanced=False, seed=args.seed,
                          bank_journal=full_journal)
    except Exception as exc:  # noqa: BLE001 - top-level CLI guard
        print(f"error: {exc}", file=sys.stderr)
        return 1

    # Small pointer manifest under evals/fixtures (data files themselves live
    # under examples/, which the skill validator allows).
    if root == (skill_root / "examples").resolve():
        fx = skill_root / "evals" / "fixtures"
        fx.mkdir(parents=True, exist_ok=True)
        pointer = {
            "entity": ENTITY, "fictional": True, "seed": args.seed,
            "generate_command": "python scripts/make_synthetic_fixtures.py",
            "balanced_dir": "examples/balanced", "unbalanced_dir": "examples/unbalanced",
            "balanced": m_bal, "unbalanced": m_unb,
        }
        (fx / "manifest.json").write_text(
            json.dumps(pointer, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    else:
        pointer_path = root / "manifest.json"
        pointer_path.write_text(json.dumps(
            {"entity": ENTITY, "fictional": True, "seed": args.seed,
             "balanced": m_bal, "unbalanced": m_unb}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")

    print(f"wrote balanced book:   {balanced_dir}")
    print(f"wrote unbalanced book: {unbalanced_dir}")
    print(f"entity (fictional): {ENTITY}")
    print(f"journal debit=credit={td} bank_rows={len(rows)} final_bank={rows[-1]['balance']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
