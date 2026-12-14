#!/usr/bin/env python3
"""Build profit statement, trial balance and balance sheet from normalized CSVs.

Input directory is produced by extract_ledgers.py and must contain
journal.csv and opening_trial_balance.csv (bank_statement.csv is used for
the bank reconciliation sheet and ending-balance traceability).

Conventions (see references/accounting-rules.md):
- The journal is the pre-closing ledger; the builder closes profit-and-loss
  accounts to 3103 本年利润 unless the journal already contains 3103 lines.
- Profit statement "cumulative" is year-to-date: opening profit-and-loss
  balances (or an opening 3103 balance) plus the current period.
- Money is Decimal; presentation follows the prefix mapping in this file.

Outputs in --output: statements.xlsx (利润表/科目余额表/资产负债表/
银行流水核对表/损益明细表/数据溯源说明） plus profit_statement.csv,
trial_balance.csv, balance_sheet.csv for validate_balance.py.
Exit codes: 0 success, 1 unbalanced input refused, 2 input/IO error.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

CENT = Decimal("0.01")
ZERO = Decimal("0.00")

def D(raw, where="amount") -> Decimal:
    if raw is None or str(raw).strip() in ("", "-"):
        return ZERO
    try:
        return Decimal(str(raw).replace(",", "")).quantize(CENT)
    except InvalidOperation:
        raise ValueError(f"cannot parse {where}: {raw!r}") from None

def read_csv(path: Path):
    with path.open(newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    return [{(k or "").strip(): (v.strip() if isinstance(v, str) else v) for k, v in r.items()} for r in rows]

# Profit-and-loss categories by account-code prefix. Revenue-like lines are
# credit-positive; expense-like lines are debit-positive.
PL_LINES = [
    ("营业收入", ("5001", "5051"), "credit"),
    ("营业成本", ("5401", "5402"), "debit"),
    ("税金及附加", ("5403",), "debit"),
    ("销售费用", ("5601",), "debit"),
    ("管理费用", ("5602",), "debit"),
    ("财务费用", ("5603",), "debit"),   # net: interest income (credit) reduces it
    ("营业外收入", ("5301",), "credit"),
    ("营业外支出", ("5711", "5712"), "debit"),
    ("所得税费用", ("5801",), "debit"),
]
PL_PREFIXES = tuple(p for _, ps, _ in PL_LINES for p in ps)

def in_prefixes(code: str, prefixes) -> bool:
    return any(code.startswith(p) for p in prefixes)

def fmt(value: Decimal) -> str:
    return "" if value == 0 else f"{value:,.2f}"

def money_str(value: Decimal) -> str:
    return f"{value:,.2f}"

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--normalized", required=True, help="directory from extract_ledgers.py")
    ap.add_argument("--output", required=True, help="output directory for statements")
    ap.add_argument("--company", default="", help="entity name printed on statements (pass explicitly)")
    ap.add_argument("--period-label", default="", help="period label for titles (default: journal date range)")
    ap.add_argument("--reconciliation-csv", default="",
                    help="optional reconciliation.csv from reconcile_bank.py for the bank sheet")
    args = ap.parse_args(argv)

    norm = Path(args.normalized)
    journal_path, opening_path = norm / "journal.csv", norm / "opening_trial_balance.csv"
    bank_path = norm / "bank_statement.csv"
    for p in (journal_path, opening_path):
        if not p.is_file():
            print(f"error: required normalized file not found: {p}", file=sys.stderr)
            return 2
    company = args.company.strip()
    if not company:
        company = "未指定企业名称"
        print("warning: --company not given; titles say 未指定企业名称. Ask the user for the correct name.", file=sys.stderr)
    try:
        journal = read_csv(journal_path)
        opening = read_csv(opening_path)
        bank = read_csv(bank_path) if bank_path.is_file() else []
        recon_rows = read_csv(Path(args.reconciliation_csv)) if args.reconciliation_csv else []

        # ---- aggregate opening + journal by account ----
        accounts: dict[str, dict] = {}
        def acct(code, name=""):
            a = accounts.setdefault(code, {"name": name, "open_d": ZERO, "open_c": ZERO,
                                           "per_d": ZERO, "per_c": ZERO})
            if name:
                a["name"] = name
            return a
        for r in opening:
            a = acct(r.get("account_code", ""), r.get("account_name", ""))
            a["open_d"] += D(r.get("debit")); a["open_c"] += D(r.get("credit"))
        per_month_pl: dict[tuple, Decimal] = defaultdict(lambda: ZERO)  # (line, month) signed line amount
        months = set()
        for r in journal:
            a = acct(r.get("account_code", ""), r.get("account_name", ""))
            a["per_d"] += D(r.get("debit")); a["per_c"] += D(r.get("credit"))
            month = (r.get("date", "")[:7] or "unknown")
            months.add(month)
            for line_name, prefixes, kind in PL_LINES:
                if in_prefixes(r.get("account_code", ""), prefixes):
                    net = (D(r.get("credit")) - D(r.get("debit"))) if kind == "credit" else (D(r.get("debit")) - D(r.get("credit")))
                    per_month_pl[(line_name, month)] += net
        if not journal:
            print("error: journal.csv has no rows", file=sys.stderr); return 2
        months_sorted = sorted(months)
        last_month = months_sorted[-1]
        period_label = args.period_label or f"{min(r.get('date','') for r in journal)} 至 {max(r.get('date','') for r in journal)}"

        # ---- balance gates ----
        open_d = sum((a["open_d"] for a in accounts.values()), ZERO)
        open_c = sum((a["open_c"] for a in accounts.values()), ZERO)
        per_d = sum((a["per_d"] for a in accounts.values()), ZERO)
        per_c = sum((a["per_c"] for a in accounts.values()), ZERO)
        if open_d != open_c or per_d != per_c:
            print(f"error: refusing to build from unbalanced input: opening {open_d} vs {open_c}; "
                  f"period {per_d} vs {per_c}. Fix the ledgers first.", file=sys.stderr)
            return 1

        has_3103_journal = any(r.get("account_code", "").startswith("3103") for r in journal)
        # Ensure a 3103 row exists even if absent from inputs.
        a3103 = acct("3103", "本年利润")
        pl_raw_profit = Decimal("0.00")  # credit-positive, opening PL + period PL
        for code, a in accounts.items():
            if in_prefixes(code, PL_PREFIXES):
                pl_raw_profit -= (a["open_d"] - a["open_c"]) + (a["per_d"] - a["per_c"])

        # ---- trial balance rows (presentation after closing P&L) ----
        trial_rows = []
        for code in sorted(accounts):
            a = accounts[code]
            open_net = a["open_d"] - a["open_c"]           # debit-positive
            raw_end_net = open_net + a["per_d"] - a["per_c"]
            is_pl = in_prefixes(code, PL_PREFIXES)
            if code.startswith("3103"):
                # Debit-positive net: a profit reduces it (credit balance).
                end_net = raw_end_net if has_3103_journal else raw_end_net - pl_raw_profit
                note_end = "已在编表时结转损益（利润减少借方净额）" if not has_3103_journal else "期末含序时账 3103 结转分录"
                trial_rows.append({
                    "account_code": code, "account_name": a["name"] or "本年利润",
                    "opening_debit": a["open_d"], "opening_credit": a["open_c"],
                    "period_debit": a["per_d"], "period_credit": a["per_c"],
                    "ending_debit": max(end_net, ZERO), "ending_credit": max(-end_net, ZERO),
                    "source_note": (f"期初借方 {money_str(a['open_d'])}、贷方 {money_str(a['open_c'])}；"
                                    f"本期借方 {money_str(a['per_d'])}、贷方 {money_str(a['per_c'])}；"
                                    f"损益结转 {money_str(pl_raw_profit)}；{note_end}"),
                })
                continue
            if is_pl and not has_3103_journal:
                end_debit = end_credit = ZERO
                note = (f"期初借方 {money_str(a['open_d'])}、贷方 {money_str(a['open_c'])}；"
                        f"本期借方 {money_str(a['per_d'])}、贷方 {money_str(a['per_c'])}；期末已结转本年利润，余额为零")
            else:
                end_debit, end_credit = max(raw_end_net, ZERO), max(-raw_end_net, ZERO)
                note = (f"期初借方 {money_str(a['open_d'])}、贷方 {money_str(a['open_c'])}；"
                        f"本期借方 {money_str(a['per_d'])}、贷方 {money_str(a['per_c'])}；期末=期初+借方-贷方")
            trial_rows.append({
                "account_code": code, "account_name": a["name"],
                "opening_debit": a["open_d"], "opening_credit": a["open_c"],
                "period_debit": a["per_d"], "period_credit": a["per_c"],
                "ending_debit": end_debit, "ending_credit": end_credit, "source_note": note,
            })
        trial_by_code = {r["account_code"]: r for r in trial_rows}

        def end_net_credit(code):
            r = trial_by_code.get(code)
            return ZERO if r is None else r["ending_credit"] - r["ending_debit"]
        def sum_end_credit(prefixes):
            return sum((r["ending_credit"] - r["ending_debit"] for c, r in trial_by_code.items() if in_prefixes(c, prefixes)), ZERO)
        def sum_end_debit(prefixes):
            return sum((r["ending_debit"] - r["ending_credit"] for c, r in trial_by_code.items() if in_prefixes(c, prefixes)), ZERO)

        # ---- profit statement ----
        def line_amounts(line_name, prefixes, kind):
            prior = ZERO
            for code, a in accounts.items():
                if in_prefixes(code, prefixes):
                    net_open = a["open_d"] - a["open_c"]
                    prior += (-net_open if kind == "credit" else net_open)
            period = sum(per_month_pl.get((line_name, m), ZERO) for m in months_sorted)
            current = per_month_pl.get((line_name, last_month), ZERO)
            return prior, current, period, prior + period
        profit_rows_raw = []
        vals = {}
        for line_name, prefixes, kind in PL_LINES:
            prior, current, period, cum = line_amounts(line_name, prefixes, kind)
            vals[line_name] = (current, cum)
            parts = "; ".join(f"{m}: {money_str(per_month_pl.get((line_name, m), ZERO))}" for m in months_sorted)
            note = (f"期初累计 {money_str(prior)}；本期按月 {parts}；"
                    f"本年累计=期初累计+本期发生额={money_str(cum)}（来源：journal.csv 科目 "
                    f"{','.join(prefixes)}）")
            profit_rows_raw.append({"item": line_name, "current": current, "cumulative": cum, "note": note})
        def calc(current_map, cum_map):
            rev, cost = cum_map["营业收入"], cum_map["营业成本"]
            op = rev - cost - cum_map["税金及附加"] - cum_map["销售费用"] - cum_map["管理费用"] - cum_map["财务费用"]
            pretax = op + cum_map["营业外收入"] - cum_map["营业外支出"]
            net = pretax - cum_map["所得税费用"]
            return {"营业利润": op, "利润总额": pretax, "净利润": net}
        # current-month map keyed same way for subtotals
        cur_map = {k: v[0] for k, v in vals.items()}
        cum_map = {k: v[1] for k, v in vals.items()}
        cur_sub = calc(cur_map, cur_map); cum_sub = calc(cum_map, cum_map)
        profit_rows = []
        inserted = set()
        for r in profit_rows_raw:
            profit_rows.append(r)
            if r["item"] == "财务费用":
                profit_rows.append({"item": "营业利润", "current": cur_sub["营业利润"], "cumulative": cum_sub["营业利润"],
                                    "note": "营业利润=营业收入-营业成本-税金及附加-销售费用-管理费用-财务费用"})
            if r["item"] == "营业外支出":
                profit_rows.append({"item": "利润总额", "current": cur_sub["利润总额"], "cumulative": cum_sub["利润总额"],
                                    "note": "利润总额=营业利润+营业外收入-营业外支出"})
        profit_rows.append({"item": "净利润", "current": cur_sub["净利润"], "cumulative": cum_sub["净利润"],
                            "note": "净利润=利润总额-所得税费用；须与科目余额表 本年利润 期末贷方余额（减期初）勾稽"})

        # ---- balance sheet ----
        bank_end = sum_end_debit(("1002",))
        cash_end = sum_end_debit(("1001",))
        ar_net_debit = sum_end_debit(("1122",))    # >0 asset; <0 is a credit balance
        ar_asset = max(ar_net_debit, ZERO)
        advances = max(-ar_net_debit, ZERO)
        other_recv = max(sum_end_debit(("1221",)), ZERO)
        inventory = sum_end_debit(("1401", "1402", "1403", "1404", "1405", "1406", "1408"))
        fixed_net = sum_end_debit(("1601",)) + sum_end_debit(("1602",))  # 1602 net is negative
        assets_total = (cash_end + bank_end) + ar_asset + other_recv + inventory + fixed_net
        ap_end = sum_end_credit(("2202",))
        payroll_end = sum_end_credit(("2211",))
        tax_end = sum_end_credit(("2221",))
        other_pay = sum_end_credit(("2241",))
        liabilities = ap_end + advances + payroll_end + tax_end + other_pay
        paid_in = sum_end_credit(("3001",))
        retained = sum_end_credit(("3104",)) + end_net_credit("3103")
        equity = paid_in + retained
        balance_rows = [
            ("货币资金", cash_end + bank_end, f"库存现金 {money_str(cash_end)} + 银行存款 {money_str(bank_end)}（科目余额表 1001/1002 期末借方）"),
            ("银行存款", bank_end, f"科目余额表 1002 期末借方 {money_str(bank_end)}；须与银行对账单期末余额核对"),
            ("库存现金", cash_end, "科目余额表 1001 期末借方"),
            ("应收账款", ar_asset, "科目余额表 1122 期末借方余额；贷方余额已重分类至预收账款" if advances else "科目余额表 1122 期末借方余额"),
            ("其他应收款", other_recv, "科目余额表 1221 期末借方余额"),
            ("存货", inventory, "科目余额表 1401-1406、1408 期末借方余额"),
            ("固定资产净值", fixed_net, "固定资产 1601 期末借方 + 累计折旧 1602 期末净额（贷方为负）"),
            ("资产总计", assets_total, "货币资金+应收账款+其他应收款+存货+固定资产净值"),
            ("应付账款", ap_end, "科目余额表 2202 期末贷方余额"),
            ("预收账款", advances, "应收账款 1122 期末贷方余额重分类"),
            ("应付职工薪酬", payroll_end, "科目余额表 2211 期末贷方余额（已计提未支付）"),
            ("应交税费", tax_end, "科目余额表 2221 期末贷方余额"),
            ("其他应付款", other_pay, "科目余额表 2241 期末贷方余额"),
            ("负债合计", liabilities, "应付账款+预收账款+应付职工薪酬+应交税费+其他应付款"),
            ("实收资本", paid_in, "科目余额表 3001 期末贷方余额"),
            ("未分配利润", retained, f"利润分配 3104 期末贷方 {money_str(sum_end_credit(('3104',)))} + 本年利润 3103 期末贷方 {money_str(end_net_credit('3103'))}"),
            ("所有者权益合计", equity, "实收资本+未分配利润"),
            ("负债和所有者权益总计", liabilities + equity, "负债合计+所有者权益合计；须等于资产总计"),
        ]
        bank_last = ""
        if bank:
            bank_last = bank[-1].get("balance", "")
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 2

    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    # CSV exports (machine-readable; validate_balance.py consumes these).
    def export_csv(name, fields, rows):
        with (out / name).open("w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=fields); w.writeheader()
            for r in rows: w.writerow({k: r.get(k, "") for k in fields})
    export_csv("profit_statement.csv",
               ["item", "current_month_amount", "cumulative_amount", "source_note"],
               [{"item": r["item"], "current_month_amount": str(r["current"]),
                 "cumulative_amount": str(r["cumulative"]), "source_note": r["note"]} for r in profit_rows])
    export_csv("trial_balance.csv",
               ["account_code", "account_name", "opening_debit", "opening_credit",
                "period_debit", "period_credit", "ending_debit", "ending_credit", "source_note"],
               [{"account_code": r["account_code"], "account_name": r["account_name"],
                 "opening_debit": str(r["opening_debit"]), "opening_credit": str(r["opening_credit"]),
                 "period_debit": str(r["period_debit"]), "period_credit": str(r["period_credit"]),
                 "ending_debit": str(r["ending_debit"]), "ending_credit": str(r["ending_credit"]),
                 "source_note": r["source_note"]} for r in trial_rows])
    export_csv("balance_sheet.csv", ["item", "amount", "source_note"],
               [{"item": n, "amount": str(v), "source_note": s} for n, v, s in balance_rows])

    # ---- workbook ----
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
        wb = Workbook(); wb.remove(wb.active)
        title_fill = PatternFill("solid", fgColor="D9E2F3")
        hdr_fill = PatternFill("solid", fgColor="FCE4D6")
        def sheet(title, headers, rows, widths, money_cols):
            ws = wb.create_sheet(title)
            ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
            c = ws.cell(row=1, column=1, value=f"{company} — {title}")
            c.font = Font(bold=True, size=14); c.fill = title_fill; c.alignment = Alignment(horizontal="center")
            ws.cell(row=2, column=1, value=f"编制期间：{period_label}    单位：金额（保留两位小数）")
            for ci, h in enumerate(headers, start=1):
                cell = ws.cell(row=3, column=ci, value=h)
                cell.font = Font(bold=True); cell.fill = hdr_fill
            for ri, row in enumerate(rows, start=4):
                for ci, v in enumerate(row, start=1):
                    cell = ws.cell(row=ri, column=ci, value=v)
                    if ci in money_cols and isinstance(v, Decimal):
                        cell.value = float(v); cell.number_format = "#,##0.00;-#,##0.00"
                    cell.alignment = Alignment(vertical="top", wrap_text=(ci == len(headers)))
            for ci, wdt in enumerate(widths, start=1):
                ws.column_dimensions[get_column_letter(ci)].width = wdt
            ws.freeze_panes = "A4"
            ws.sheet_properties.pageSetUpPr.fitToPage = True
            return ws
        sheet("利润表", ["项目", "本月金额", "本年累计金额", "数据来源及计算过程"],
              [[r["item"], r["current"], r["cumulative"], r["note"]] for r in profit_rows],
              [18, 16, 18, 90], {2, 3})
        sheet("科目余额表", ["科目代码", "科目名称", "期初借方", "期初贷方", "本期借方", "本期贷方", "期末借方", "期末贷方", "数据来源说明"],
              [[r["account_code"], r["account_name"], r["opening_debit"], r["opening_credit"], r["period_debit"],
                r["period_credit"], r["ending_debit"], r["ending_credit"], r["source_note"]] for r in trial_rows],
              [12, 24, 14, 14, 14, 14, 14, 14, 90], {3, 4, 5, 6, 7, 8})
        sheet("资产负债表", ["项目", "期末金额", "数据来源及计算过程"],
              [[n, v, s] for n, v, s in balance_rows], [22, 18, 90], {2})
        # Bank reconciliation sheet.
        recon_by_key = {}
        for r in recon_rows:
            recon_by_key[(r.get("bank_date", ""), r.get("bank_summary", ""), r.get("inflow", ""), r.get("outflow", ""))] = r
        bank_sheet_rows = []
        for r in bank:
            rec = recon_by_key.get((r.get("date", ""), r.get("summary", ""), r.get("inflow", ""), r.get("outflow", "")))
            if rec:
                bank_sheet_rows.append([r.get("date", ""), r.get("summary", ""), D(r.get("inflow")), D(r.get("outflow")),
                                        D(r.get("balance")) if r.get("balance") else None,
                                        rec.get("classification_label", ""), rec.get("counterpart_accounts", ""),
                                        rec.get("status", ""), f"来源：bank_statement.csv；序时账分录 {rec.get('journal_entry_id','')}"])
            else:
                bank_sheet_rows.append([r.get("date", ""), r.get("summary", ""), D(r.get("inflow")), D(r.get("outflow")),
                                        D(r.get("balance")) if r.get("balance") else None, "", "",
                                        "未核对（未提供 reconciliation.csv）", "来源：bank_statement.csv"])
        sheet("银行流水核对表", ["日期", "摘要", "流入", "流出", "余额", "业务实质", "对应科目", "核对状态", "数据来源"],
              bank_sheet_rows, [12, 24, 14, 14, 14, 20, 30, 20, 40], {3, 4, 5})
        # P&L detail by account by month.
        detail_rows = []
        for (line_name, month), val in sorted(per_month_pl.items()):
            detail_rows.append([line_name, month, val, "来源：journal.csv 按科目代码前缀归集"])
        sheet("损益明细表", ["利润表项目", "月份", "金额", "说明"], detail_rows, [18, 12, 16, 50], {3})
        trace_rows = [[r["item"], r["note"]] for r in profit_rows] + \
                     [[f"{n}", s] for n, _v, s in balance_rows] + \
                     [[f"银行存款期末（对账单）", f"bank_statement.csv 最后一行余额 {bank_last}；科目余额表 1002 期末借方 {money_str(bank_end)}；须由 validate_balance.py 核对一致"]]
        sheet("数据溯源说明", ["报表项目", "计算过程与来源"], trace_rows, [24, 110], set())
        wb.save(out / "statements.xlsx")
    except Exception as exc:  # noqa: BLE001
        print(f"error: writing workbook failed: {exc}", file=sys.stderr)
        return 2

    print("build ok: statements.xlsx, profit_statement.csv, trial_balance.csv, balance_sheet.csv")
    print(f"company={company} period={period_label} accounts={len(trial_rows)} bank_rows={len(bank)}")
    print(f"net_profit_cumulative={cum_sub['净利润']} assets={assets_total} liabilities_plus_equity={liabilities + equity}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
